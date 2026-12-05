"""Explicit legacy migration, immutable raw backups and conflict-aware restore."""
from pathlib import Path
from datetime import datetime, timezone

from bs4 import BeautifulSoup

from .core import AppError, parse_json, read_text, sha256, unique_write, write_json
from .lesson import load_lesson
from .source import prepare, video_id
from .render import render
from .wordpress import WordPress, positive_id


def extract_from_html(html: str) -> tuple[str, str]:
    soup = BeautifulSoup(html, 'html.parser')
    identifier = None
    for element in soup.find_all(['a', 'iframe']):
        url = element.get('href') or element.get('src') or ''
        try:
            identifier = video_id(url)
            break
        except AppError:
            continue
    if identifier is None:
        raise AppError('No supported YouTube URL in the legacy post.')
    for node in soup(['script', 'style', 'iframe']):
        node.decompose()
    summary = soup.select_one('.summary-section')
    if summary is None:
        for heading in soup.find_all(['h2', 'h3']):
            if 'summary' in heading.get_text().casefold():
                parts = []
                for sibling in heading.find_next_siblings():
                    if sibling.name in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
                        break
                    parts.append(sibling.get_text(' ', strip=True))
                return identifier, ' '.join(parts)
    return identifier, summary.get_text(' ', strip=True) if summary else ''


def snapshot(wp: WordPress, post_id: int, job: Path, level: str, transcript: Path | None, use_summary=False):
    post = wp.get_post(post_id)
    raw = post.get('content', {}).get('raw')
    title = post.get('title', {}).get('raw')
    if not isinstance(raw, str) or not isinstance(title, str):
        raise AppError('Raw editable post content unavailable.')
    identifier, summary = extract_from_html(raw)
    if use_summary:
        if transcript or len(summary.split()) < 50:
            raise AppError('A usable legacy summary (at least 50 words) is required; do not combine source options.')
        import tempfile
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / 'summary.txt'
            path.write_text(summary, encoding='utf-8')
            prepare(identifier, level, job, path, title)
    else:
        prepare(identifier, level, job, transcript, title)
    unique_write(job / 'legacy-original.html', raw)
    write_json(job / 'legacy.json', {'post_id': positive_id(post_id), 'site': wp.base,
              'original_sha256': sha256(raw), 'title': title, 'source_kind': 'legacy_summary' if use_summary else 'transcript',
              'captured_at': datetime.now(timezone.utc).isoformat()})


def _original(wp, job):
    metadata = parse_json(read_text(job / 'legacy.json'))
    raw = read_text(job / 'legacy-original.html')
    if metadata['site'] != wp.base or sha256(raw) != metadata['original_sha256']:
        raise AppError('Legacy backup or destination site does not match.')
    return metadata, raw


def replace(wp: WordPress, job: Path):
    metadata, raw = _original(wp, job)
    post = wp.get_post(metadata['post_id'])
    new = render(job)
    current = post.get('content', {}).get('raw')
    if current == new:
        return post
    if current != raw or post.get('title', {}).get('raw') != metadata['title']:
        raise AppError('Legacy post has changed since backup; refusing to overwrite.')
    result = wp.request('POST', f"posts/{metadata['post_id']}", json={'content': new})
    if result.get('content', {}).get('raw') != new:
        raise AppError('Legacy update not verified; inspect WordPress.')
    return result


def restore(wp: WordPress, job: Path):
    metadata, raw = _original(wp, job)
    post = wp.get_post(metadata['post_id'])
    current = post.get('content', {}).get('raw')
    if current == raw:
        return post
    if current != render(job):
        raise AppError('Legacy content changed after migration; refusing to restore over newer edits.')
    result = wp.request('POST', f"posts/{metadata['post_id']}", json={'content': raw})
    if result.get('content', {}).get('raw') != raw:
        raise AppError('Restoration not verified.')
    return result
