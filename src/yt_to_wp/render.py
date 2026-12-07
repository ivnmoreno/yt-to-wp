"""Trusted templates; all generated content is escaped as plain text."""
import re
from pathlib import Path

from jinja2 import Environment, StrictUndefined
from markupsafe import Markup, escape

from .core import atomic_write
from .lesson import ASSETS, load_lesson
from .source import canonical_url


def render(job: Path, standalone: bool = False) -> str:
    lesson = load_lesson(job)
    vocabulary = {v['term'].casefold(): v for v in lesson['vocabulary']}
    pattern = re.compile(r'(?<!\w)(' + '|'.join(re.escape(v['term']) for v in
                         sorted(lesson['vocabulary'], key=lambda x: -len(x['term']))) + r')(?!\w)', re.I)
    def highlight(text):
        pieces = []
        start = 0
        for match in pattern.finditer(text):
            v = vocabulary.get(match.group().casefold())
            if not v:
                continue
            pieces.append(escape(text[start:match.start()]))
            pieces.append(Markup('<button type="button" class="live-vocab" aria-expanded="false" data-speak="{}">{}</button><span class="tooltip" hidden>{} · {}</span>').format(v['term'], match.group(), v['ipa'], v['definition']))
            start = match.end()
        pieces.append(escape(text[start:]))
        return Markup('').join(pieces)
    env = Environment(autoescape=True, undefined=StrictUndefined)
    template = env.from_string(ASSETS.joinpath('lesson.html').read_text(encoding='utf-8'))
    result = template.render(lesson=lesson, highlight=highlight, url=canonical_url(lesson['video_id']),
                             css=Markup(ASSETS.joinpath('lesson.css').read_text(encoding='utf-8')),
                             js=Markup(ASSETS.joinpath('lesson.js').read_text(encoding='utf-8')),
                             word_bank=sorted(q['answer'] for q in lesson['chunk_exercises']),
                             facts=[dict(question=q['statement'], options=['Fact', 'Fiction'],
                                         answer=0 if q['fact'] else 1, evidence=q['evidence']) for q in lesson['fact_fiction']])
    if standalone:
        return '<!doctype html><html lang="en-US"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>' + str(escape(lesson['title'])) + '</title></head><body>' + result + '</body></html>\n'
    # Compact inter-tag whitespace to reduce WordPress wpautop interference, never touch JS.
    return result


def render_preview(job: Path) -> None:
    atomic_write(job / 'preview.html', render(job, standalone=True))
