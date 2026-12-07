"""Offline security regressions for v0.2.2; no real service credentials."""
import subprocess
import sys
from unittest.mock import Mock, patch

import pytest

from yt_to_wp import legacy, source
from yt_to_wp.cli import main
from yt_to_wp.core import AppError, Settings, parse_json, sha256, trusted_endpoint, write_json
from yt_to_wp.providers import HTTP, generate
from yt_to_wp.render import render
from yt_to_wp.wordpress import WordPress


@pytest.mark.parametrize('payload', ['1e9999', '-1e9999', '{"x":[1e999]}', b'{"x":NaN}'])
def test_nonfinite_json(payload):
    with pytest.raises(AppError, match='Non-finite'):
        parse_json(payload)


@pytest.mark.parametrize('payload', [b'{"x":1,"x":2}', b'{"x":1e999}', b'[' * 34 + b']' * 34])
def test_provider_strict_json(payload):
    http = HTTP()
    response = Mock(status_code=200)
    response.__enter__ = Mock(return_value=response)
    response.__exit__ = Mock(return_value=False)
    response.iter_content.return_value = [payload]
    try:
        with patch.object(http.session, 'request', return_value=response):
            with pytest.raises(AppError):
                http.json('GET', 'https://example.org')
    finally:
        http.close()


@pytest.mark.parametrize('url', ['https://trusted.example.evil/v1', 'https://trusted.example:444/v1',
                                 'https://other.example/v1', 'https://trusted.example:0/v1'])
def test_origin_mismatch(url):
    with pytest.raises(AppError):
        trusted_endpoint(url, 'https://trusted.example')


def test_origin_valid_and_custom():
    assert trusted_endpoint('https://trusted.example:443/v1', 'https://trusted.example') == 'https://trusted.example:443/v1'
    with pytest.raises(AppError):
        trusted_endpoint('https://trusted.example/v1', 'https://trusted.example/invalid')
    assert trusted_endpoint('https://api.groq.com/openai/v1', defaults=('https://api.groq.com',))


def test_llm_mismatch_no_network(job, tmp_path):
    (job / 'lesson.json').unlink()
    path = tmp_path / 'settings'
    path.write_text('LLM_BASE_URL=https://other.example/v1\nLLM_TRUSTED_ORIGIN=https://trusted.example\n')
    http = Mock()
    with pytest.raises(AppError, match='not approved'):
        generate(job, Settings(path), http)
    http.json.assert_not_called()


def test_wordpress_mismatch_no_network(tmp_path):
    path = tmp_path / 'settings'
    path.write_text('WORDPRESS_URL=https://other.example/wp-json/wp/v2\nWORDPRESS_TRUSTED_ORIGIN=https://trusted.example\n')
    http = Mock()
    with pytest.raises(AppError, match='not approved'):
        WordPress(Settings(path), http)
    http.json.assert_not_called()


@pytest.mark.parametrize('raw', ['<script>x()</script>', '<img src=x onerror=x()>',
                                 '<a href="javascript:x()">link</a>', '<!-- wp:html -->',
                                 '[shortcode]', '<svg><a/></svg>', '<p style="color:red">x</p>'])
def test_legacy_inspection_flags(raw):
    assert legacy.inspect_original(raw)


def test_legacy_inspect_and_acknowledgment(job, capsys):
    raw = '<script>x()</script>'
    (job / 'legacy-original.html').write_text(raw)
    wp = Mock(base='https://trusted.example/wp-json/wp/v2')
    write_json(job / 'legacy.json', {'site': wp.base, 'post_id': 1,
                                    'original_sha256': sha256(raw), 'title': 'old'})
    assert main(['legacy-inspect', str(job)]) == 0
    assert 'non-basic HTML elements' in capsys.readouterr().out
    with pytest.raises(AppError, match='acknowledge'):
        legacy.restore(wp, job)
    wp.get_post.assert_not_called()
    with pytest.raises(SystemExit):
        main(['legacy-restore', str(job), '--confirm'])
    before = {'id': 1, 'title': {'raw': 'old'}, 'content': {'raw': render(job)}, 'status': 'draft'}
    changed = dict(before, status='publish')
    wp.get_post.side_effect = [before, changed]
    with pytest.raises(AppError, match='preflight'):
        legacy.restore(wp, job, acknowledge_original_html=True)
    wp.request.assert_not_called()


def test_legacy_basic_html():
    assert legacy.inspect_original('<p>Hello <a href="https://example.org">world</a></p>') == []


def test_caption_workspace_limits(tmp_path, monkeypatch):
    monkeypatch.setattr(source, 'YT_FILE_LIMIT', 10)
    (tmp_path / 'caption.en.vtt').write_bytes(b'x' * 11)
    with pytest.raises(AppError, match='resource limits'):
        source._workspace_size(tmp_path)


def test_caption_workspace_rejects_symlink(tmp_path):
    target = tmp_path / 'target'
    target.write_text('test')
    try:
        (tmp_path / 'link').symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip('Symlinks not available')
    with pytest.raises(AppError, match='symbolic link'):
        source._workspace_size(tmp_path)


def test_subprocess_bounded_stdout(tmp_path, monkeypatch):
    real_popen = subprocess.Popen
    monkeypatch.setattr(source, 'YT_FILE_LIMIT', 64)

    def launch(_command, **kwargs):
        return real_popen([sys.executable, '-c', 'print("x" * 10000)'], **kwargs)

    monkeypatch.setattr(source.subprocess, 'Popen', launch)
    with pytest.raises(AppError, match='resource limits|output exceeded'):
        source._yt([], 'Example1234', tmp_path)


def test_subprocess_timeout(tmp_path, monkeypatch):
    real_popen = subprocess.Popen
    monkeypatch.setattr(source, 'YT_TIMEOUT', 0.1)
    processes = []

    def launch(_command, **kwargs):
        process = real_popen([sys.executable, '-c', 'import time; time.sleep(20)'], **kwargs)
        processes.append(process)
        return process

    monkeypatch.setattr(source.subprocess, 'Popen', launch)
    with pytest.raises(AppError, match='timed out'):
        source._yt([], 'Example1234', tmp_path)
    assert processes[0].poll() is not None


def test_workspace_entry_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(source, 'YT_MAX_FILES', 1)
    (tmp_path / 'one').mkdir()
    (tmp_path / 'two').mkdir()
    with pytest.raises(AppError, match='resource limits'):
        source._workspace_size(tmp_path)


def test_workspace_aggregate_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(source, 'YT_DIRECTORY_LIMIT', 15)
    for name in ('one', 'two'):
        (tmp_path / name).write_bytes(b'x' * 8)
    with pytest.raises(AppError, match='resource limits'):
        source._workspace_size(tmp_path)
