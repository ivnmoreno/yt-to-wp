import io
import json
from unittest.mock import Mock, patch

import pytest
from PIL import Image

from yt_to_wp.core import AppError, Settings
from yt_to_wp.providers import HTTP, HTTPError, facebook_scrape, generate, generate_image, safe_png


def settings(tmp_path):
    p=tmp_path/'env'
    p.write_text('LLM_BASE_URL=https://llm.example/v1\nLLM_TRUSTED_ORIGIN=https://llm.example\nLLM_API_KEY=test-key\nLLM_MODEL=test-model\nTOGETHER_API_KEY=test-key\nFB_ACCESS_TOKEN=test-token\nFB_GRAPH_VERSION=v99.0\n')
    return Settings(p)


def test_http_redirect_no_follow():
    http=HTTP()
    response=Mock(status_code=302)
    response.__enter__=Mock(return_value=response)
    response.__exit__=Mock(return_value=False)
    with patch.object(http.session,'request',return_value=response) as req:
        with pytest.raises(HTTPError):
            http.json('GET','https://example.org')
        assert req.call_args.kwargs['allow_redirects'] is False
        assert req.call_args.kwargs['timeout'] == (10,90)
    http.close()


def test_http_body_bound():
    http=HTTP()
    response=Mock(status_code=200)
    response.__enter__=Mock(return_value=response)
    response.__exit__=Mock(return_value=False)
    response.iter_content.return_value=[b'123456']
    with patch.object(http.session,'request',return_value=response):
        with pytest.raises(AppError, match='size limit'):
            http.json('GET','https://example.org',limit=5)
    http.close()


def test_generate_offline_mock(job,tmp_path):
    content=(job/'lesson.json').read_text()
    (job/'lesson.json').unlink()
    http=Mock()
    http.json.return_value={'choices':[{'finish_reason':'stop','message':{'content':content}}]}
    generate(job,settings(tmp_path),http)
    assert json.loads((job/'lesson.json').read_text())['level']=='B2'
    assert 'tools' not in http.json.call_args.kwargs['json']
    with pytest.raises(AppError):
        generate(job,settings(tmp_path),http)


def test_generate_rejects_truncation(job,tmp_path):
    (job/'lesson.json').unlink()
    http=Mock()
    http.json.return_value={'choices':[{'finish_reason':'length','message':{'content':'{}'}}]}
    with pytest.raises(AppError):
        generate(job,settings(tmp_path),http)
    assert not (job/'lesson.json').exists()


def test_image_validation():
    output=io.BytesIO()
    Image.new('RGB',(16,9)).save(output,'JPEG')
    assert safe_png(output.getvalue()).startswith(b'\x89PNG')
    with pytest.raises(AppError):
        safe_png(b'<svg onload="evil"/>')
    output=io.BytesIO()
    Image.new('RGB',(4097,1)).save(output,'PNG')
    with pytest.raises(AppError):
        safe_png(output.getvalue())


def test_image_no_retry_unknown(tmp_path):
    http=Mock()
    http.json.side_effect=AppError('unknown outcome')
    with pytest.raises(AppError):
        generate_image('sample',settings(tmp_path),http)
    assert http.json.call_count==1


def test_image_retry_429(tmp_path):
    import base64
    output=io.BytesIO()
    Image.new('RGB',(16,9)).save(output,'PNG')
    http=Mock()
    http.json.side_effect=[HTTPError(429),{'data':[{'b64_json':base64.b64encode(output.getvalue()).decode()}]}]
    with patch('yt_to_wp.providers.time.sleep'):
        assert generate_image('sample',settings(tmp_path),http).startswith(b'\x89PNG')
    assert http.json.call_count==2
    assert http.json.call_args.kwargs['json']['height']==720


def test_social_failure(tmp_path):
    http=Mock()
    http.json.side_effect=HTTPError(403)
    with pytest.raises(HTTPError):
        facebook_scrape('https://example.org/post',settings(tmp_path),http)
    assert http.json.call_count==1
