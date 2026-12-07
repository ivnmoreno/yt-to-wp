import json
from unittest.mock import patch

import pytest

from yt_to_wp.core import AppError, Settings, https_url, parse_json, read_text, unique_write
from yt_to_wp.source import clean_vtt, prepare, video_id, _yt
from yt_to_wp.lesson import load_lesson


@pytest.mark.parametrize('url', ['Example1234', 'https://youtu.be/Example1234?t=2',
    'https://www.youtube.com/watch?v=Example1234', 'https://m.youtube.com/shorts/Example1234',
    'https://youtube.com/live/Example1234', 'https://youtube.com/embed/Example1234'])
def test_video_id(url):
    assert video_id(url) == 'Example1234'


@pytest.mark.parametrize('url', ['../Example1234', 'https://youtube.com.evil/watch?v=Example1234',
    'https://user@youtube.com/watch?v=Example1234', 'http://youtube.com/watch?v=Example1234',
    'https://youtube.com:444/watch?v=Example1234', 'https://youtube.com/watch?v=Example1234&v=Other123456',
    'https://youtu.be/Example1234;touch', 'https://youtube.com/watch?v=$(id)', 'https://youtu.be/Example1234\n'])
def test_reject_video(url):
    with pytest.raises(AppError):
        video_id(url)


@pytest.mark.parametrize('url', ['http://example.org','https://user:secret@example.org',
    'https://example.org?a=b','https://example.org/#x','https://example.org:bad'])
def test_https(url):
    with pytest.raises(AppError):
        https_url(url)


@pytest.mark.parametrize('text', ['{"a":1,"a":2}', '{"x":NaN}', '[Infinity]', '{', '['*1100+']'*1100])
def test_bad_json(text):
    with pytest.raises(AppError):
        parse_json(text)


def test_dotenv(tmp_path, monkeypatch):
    path = tmp_path / '.env'
    path.write_text('WORDPRESS_APP_PASSWORD=private-value\nLLM_MODEL=${WORDPRESS_APP_PASSWORD}\n')
    monkeypatch.setenv('WORDPRESS_APP_PASSWORD', 'override')
    config = Settings(path)
    assert config.require('WORDPRESS_APP_PASSWORD') == 'override'
    assert config.get('LLM_MODEL') == '${WORDPRESS_APP_PASSWORD}'
    assert 'override' not in repr(config)
    with pytest.raises(AppError, match='MISSING_KEY'):
        config.require('MISSING_KEY')


def test_local_prepare(tmp_path):
    source = tmp_path / 'input.vtt'
    source.write_text('WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nHello &amp; welcome.\n\n00:00:01.000 --> 00:00:02.000\nHello &amp; welcome.\nWorld.\n')
    job = tmp_path / 'new'
    prepare('Example1234','C1',job,source,'Example')
    assert (job/'transcript.txt').read_text() == 'Hello & welcome.\nWorld.'
    assert json.loads((job/'source.json').read_text())['level'] == 'C1'
    with pytest.raises(AppError):
        prepare('Example1234','C1',job,source,'Example')


def test_vtt_note_and_metadata():
    text = 'WEBVTT\n\nNOTE ignore this\n00:00:00.000 --> 00:00:01.000\nnot speech\n\n1\n00:00:01.000 --> 00:00:02.000\n<c>Real</c> speech\n'
    assert clean_vtt(text) == 'Real speech'
    with pytest.raises(AppError):
        clean_vtt('WEBVTT\n\nNOTE no speech')


def test_subprocess_no_shell(tmp_path, monkeypatch):
    monkeypatch.setenv('WORDPRESS_APP_PASSWORD','secret')
    with patch('yt_to_wp.source.subprocess.Popen') as popen:
        process = popen.return_value.__enter__.return_value
        process.poll.return_value = 0
        assert _yt(['--get-title'],'Example1234',tmp_path) == ''
        args, kwargs = popen.call_args
        assert isinstance(args[0], list) and args[0][-2] == '--'
        assert '--ignore-config' in args[0] and '--no-plugin-dirs' in args[0]
        assert 'WORDPRESS_APP_PASSWORD' not in kwargs['env']
        assert not kwargs.get('shell')


def test_bound_and_immutable(tmp_path):
    path = tmp_path / 'sample'
    unique_write(path, 'hello')
    with pytest.raises(FileExistsError):
        unique_write(path, 'other')
    with pytest.raises(AppError):
        read_text(path, 3)


def test_tampered_source(job):
    (job/'transcript.txt').write_text('changed')
    with pytest.raises(AppError, match='snapshot'):
        load_lesson(job)
