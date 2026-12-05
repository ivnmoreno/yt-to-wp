from unittest.mock import patch

from yt_to_wp.cli import main


def test_offline_cli(job, capsys):
    assert main(['validate', str(job)]) == 0
    assert main(['render', str(job)]) == 0
    assert main(['prompt', str(job)]) == 0
    assert (job/'generation-prompt.txt').exists()
    assert (job/'preview.html').read_text().startswith('<!doctype html>')
    assert 'OK: render' in capsys.readouterr().out


def test_cli_prepare(tmp_path):
    transcript=tmp_path/'input.txt'
    transcript.write_text('Some text.')
    job=tmp_path/'job'
    assert main(['prepare','Example1234',str(job),'--transcript',str(transcript),'--title','Title'])==0
    assert main(['prepare','Example1234',str(job),'--transcript',str(transcript),'--title','Title'])==1


def test_batch_isolated_and_resumable(tmp_path):
    queue=tmp_path/'queue'
    queue.write_text('https://youtu.be/Example1234\ninvalid\nhttps://youtu.be/Example1234\n')
    original=queue.read_text()
    with patch('yt_to_wp.source.download',return_value=('Title','Source text','WEBVTT')) as download:
        assert main(['batch-prepare',str(queue),str(tmp_path/'jobs')])==1
        assert download.call_count==1
    assert queue.read_text()==original
    assert (tmp_path/'jobs'/'Example1234-B2'/'source.json').exists()


def test_missing_credentials(job,tmp_path,capsys):
    assert main(['--env-file',str(tmp_path/'absent'),'draft',str(job)])==1
    assert 'WORDPRESS_URL' in capsys.readouterr().err


def test_batch_build_existing_job(job, tmp_path):
    with patch('yt_to_wp.cli.generate') as generate:
        assert main(['batch-build', str(job.parent)]) == 0
        generate.assert_not_called()
    assert (job/'preview.html').exists()
