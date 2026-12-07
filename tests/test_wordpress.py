from unittest.mock import Mock
import sqlite3
from contextlib import closing

import pytest

from yt_to_wp.core import AppError, Settings
from yt_to_wp.lesson import load_lesson
from yt_to_wp.render import render
from yt_to_wp.wordpress import WordPress, slug_for, write_lock
from yt_to_wp import legacy


def client(tmp_path):
    p=tmp_path/'env'
    p.write_text('WORDPRESS_URL=https://site.example/wp-json/wp/v2\nWORDPRESS_TRUSTED_ORIGIN=https://site.example\nWORDPRESS_USERNAME=user\nWORDPRESS_APP_PASSWORD=secret\n')
    return WordPress(Settings(p),Mock())


def remote(job,status='draft'):
    lesson=load_lesson(job)
    return {'id':23,'slug':slug_for(lesson),'status':status,'title':{'raw':f"[{lesson['level']}] {lesson['title']}"},'content':{'raw':render(job)},'link':'https://site.example/post'}


def test_draft_first_and_idempotent(job,tmp_path):
    wp=client(tmp_path)
    result=remote(job)
    wp.http.json.side_effect=[[],[],[],result]
    assert wp.draft(job)==result
    payload=wp.http.json.call_args.kwargs['json']
    assert payload['status']=='draft' and payload['slug']==result['slug']
    wp.http.json.side_effect=None
    wp.http.json.return_value=[result]
    assert wp.draft(job)==result
    assert wp.http.json.call_args.args[0]=='GET'


def test_publish_requires_draft(job,tmp_path):
    wp=client(tmp_path)
    wp.http.json.return_value=[]
    with pytest.raises(AppError,match='draft'):
        wp.publish(job)
    assert wp.http.json.call_count==1


def test_publish_rechecks_raw(job,tmp_path):
    wp=client(tmp_path)
    result=remote(job)
    result['content']['raw']='changed'
    wp.http.json.return_value=[result]
    with pytest.raises(AppError,match='differs'):
        wp.publish(job)
    assert wp.http.json.call_count==1


def test_publish(job,tmp_path):
    wp=client(tmp_path)
    wp.http.json.side_effect=[[remote(job)],remote(job),remote(job,'publish')]
    assert wp.publish(job)['status']=='publish'
    assert wp.http.json.call_args.kwargs['json']=={'status':'publish'}


def test_slug_case_sensitive(job):
    lesson=load_lesson(job)
    second=dict(lesson,video_id=lesson['video_id'].lower())
    assert slug_for(lesson)!=slug_for(second)


def test_lock_audit(tmp_path):
    path=tmp_path/'audit.sqlite3'
    with write_lock(path,'draft'):
        pass
    with pytest.raises(AppError):
        with write_lock(path,'publish'):
            raise AppError('fail')
    with closing(sqlite3.connect(path)) as con:
        assert con.execute('select result from audit').fetchall()==[('completed',),('failed_or_unknown',)]


def test_legacy_extract():
    html='<a href="https://youtu.be/Example1234">video</a><div class="summary-section">Hello <script>bad()</script> world</div>'
    assert legacy.extract_from_html(html)==('Example1234','Hello world')
    with pytest.raises(AppError):
        legacy.extract_from_html('<a href="https://evil.example/?v=Example1234">bad</a>')


def test_legacy_conflict(job,tmp_path):
    from yt_to_wp.core import sha256, write_json
    wp=client(tmp_path)
    raw='<p>old</p>'
    (job/'legacy-original.html').write_text(raw)
    write_json(job/'legacy.json',{'site':wp.base,'post_id':23,'original_sha256':sha256(raw),'title':'old title'})
    wp.http.json.return_value={'id':23,'title':{'raw':'old title'},'content':{'raw':'different'}}
    with pytest.raises(AppError, match='changed'):
        legacy.replace(wp,job)
    assert wp.http.json.call_count==1


def test_legacy_replace_and_restore(job,tmp_path):
    from yt_to_wp.core import sha256, write_json
    wp=client(tmp_path)
    raw='<p>old</p>'
    new=render(job)
    (job/'legacy-original.html').write_text(raw)
    write_json(job/'legacy.json',{'site':wp.base,'post_id':23,'original_sha256':sha256(raw),'title':'old title'})
    before={'id':23,'title':{'raw':'old title'},'content':{'raw':raw}}
    after={'id':23,'title':{'raw':'old title'},'content':{'raw':new}}
    wp.http.json.side_effect=[before,before,after,after,after,before]
    assert legacy.replace(wp,job)==after
    assert legacy.restore(wp,job,acknowledge_original_html=True)==before


def test_legacy_snapshot(tmp_path):
    wp=client(tmp_path)
    raw='<a href="https://youtu.be/Example1234">video</a><p>old</p>'
    wp.http.json.return_value={'id':23,'title':{'raw':'Original'},'content':{'raw':raw}}
    transcript=tmp_path/'input.txt'
    transcript.write_text('Source text.')
    job=tmp_path/'legacy'
    legacy.snapshot(wp,23,job,'B2',transcript)
    assert (job/'legacy-original.html').read_text()==raw
    assert (job/'legacy.json').exists()


def test_media_reuse(job,tmp_path):
    wp=client(tmp_path)
    lesson=load_lesson(job)
    from yt_to_wp.core import sha256
    slug='ytwp-image-'+sha256(lesson['video_id'])[:24]
    wp.http.json.return_value=[{'id':7,'slug':slug,'mime_type':'image/png'}]
    assert wp.media(lesson,generate=True)==7
    assert wp.http.json.call_count==1


def test_legacy_duplicate_title(job,tmp_path):
    wp=client(tmp_path)
    result=remote(job)
    wp.http.json.side_effect=[[],[result]]
    with pytest.raises(AppError,match='legacy post'):
        wp.draft(job)
    assert wp.http.json.call_count==2


def test_social_host_check(tmp_path):
    wp=client(tmp_path)
    assert wp.verify_public_url('https://site.example/post')=='https://site.example/post'
    with pytest.raises(AppError):
        wp.verify_public_url('https://evil.example/post')


def test_publish_preflight_detects_concurrent_changes(job, tmp_path):
    wp = client(tmp_path)
    before = remote(job)
    fresh = remote(job)
    fresh['modified_gmt'] = '2026-12-07T08:00:00'
    wp.http.json.side_effect = [[before], fresh]
    with pytest.raises(AppError, match='revision changed'):
        wp.publish(job)
    assert all(call.args[0] == 'GET' for call in wp.http.json.call_args_list)


def test_publish_response_identity(job, tmp_path):
    wp = client(tmp_path)
    response = dict(remote(job, 'publish'), id=24)
    wp.http.json.side_effect = [[remote(job)], remote(job), response]
    with pytest.raises(AppError, match='identity'):
        wp.publish(job)
