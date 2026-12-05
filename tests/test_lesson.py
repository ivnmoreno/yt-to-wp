import json

import pytest
from bs4 import BeautifulSoup

from yt_to_wp.core import AppError
from yt_to_wp.lesson import load_lesson, generation_prompt
from yt_to_wp.render import render


@pytest.mark.parametrize('edit', [
    lambda x: x.update(extra='unknown'),
    lambda x: x.update(level='C2'),
    lambda x: x['vocabulary'].pop(),
    lambda x: x['vocabulary'][0].update(term='not mentioned'),
    lambda x: x['vocabulary'][1].update(term=x['vocabulary'][0]['term']),
    lambda x: x['gap_exercises'][0].update(answer='foreign'),
    lambda x: x['gap_exercises'][0].update(sentence='missing blank'),
    lambda x: x['gap_exercises'][1].update(answer=x['gap_exercises'][0]['answer']),
    lambda x: x['chunk_exercises'][0].update(answer='not a chunk'),
    lambda x: x['quiz'][0].update(answer=3),
    lambda x: x['quiz'][0].update(options=['same','same','third']),
    lambda x: x['fact_fiction'][0].update(evidence='Invented evidence'),
    lambda x: x.update(title='[B2] Already prefixed'),
    lambda x: x.update(title='   '),
])
def test_invalid_lesson(job, edit):
    p = job/'lesson.json'
    data = json.loads(p.read_text())
    edit(data)
    p.write_text(json.dumps(data))
    with pytest.raises(AppError):
        load_lesson(job)


def test_render_counts_and_repeatability(job):
    html = render(job)
    assert html == render(job)
    soup = BeautifulSoup(html, 'html.parser')
    assert len(soup.select('tbody tr')) == 15
    assert len(soup.select('input[data-answer]')) == 20
    assert len(soup.select('fieldset[data-answer]')) == 15
    assert len(soup.select('.live-vocab')) >= 15
    assert len(soup.select('script')) == 1
    assert not soup.find_all(lambda t: any(k.startswith('on') for k in t.attrs))
    assert 'innerHTML' not in html


def test_xss_is_escaped(job):
    p = job/'lesson.json'
    data=json.loads(p.read_text())
    payload = '</script><img src=x onerror=alert(1)>" autofocus onfocus="alert(1)'
    data['title'] = payload
    data['vocabulary'][0]['definition'] = payload
    data['gap_exercises'][0]['sentence'] = payload + ' ___'
    p.write_text(json.dumps(data))
    soup = BeautifulSoup(render(job), 'html.parser')
    assert len(soup.select('script')) == 1
    assert not soup.select('img, [onerror], [onfocus], [autofocus]')
    assert soup.h1.get_text() == payload


def test_prompt_untrusted(job):
    prompt = generation_prompt(job)
    assert 'untrusted source data' in prompt and 'SOURCE DATA (JSON)' in prompt
    assert 'WORDPRESS_APP_PASSWORD' not in prompt
