"""Explicit legacy migration, immutable raw backups and conflict-aware restore."""
from pathlib import Path
from datetime import datetime, timezone

from bs4 import BeautifulSoup, Comment

from .core import AppError, https_url, parse_json, read_text, sha256, unique_write, write_json
from .source import prepare, video_id
from .render import render
from .wordpress import WordPress, positive_id, same_revision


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


def _backup(job):
    metadata = parse_json(read_text(job / 'legacy.json'))
    raw = read_text(job / 'legacy-original.html')
    if sha256(raw) != metadata['original_sha256']:
        raise AppError('Legacy backup does not match its recorded digest.')
    positive_id(metadata['post_id'])
    return metadata, raw


def _original(wp, job):
    metadata, raw = _backup(job)
    if metadata['site'] != wp.base:
        raise AppError('Legacy backup destination site does not match.')
    return metadata, raw


def inspect_original(raw: str) -> list[str]:
    """Conservative review hints, not sanitization or a proof of safety."""
    soup = BeautifulSoup(raw, 'html.parser')
    allowed = {'p', 'div', 'span', 'br', 'hr', 'strong', 'b', 'em', 'i', 'u', 's',
               'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'ul', 'ol', 'li', 'blockquote',
               'pre', 'code', 'a', 'table', 'thead', 'tbody', 'tr', 'td', 'th'}
    findings = set()
    for node in soup.find_all(True):
        if node.name not in allowed:
            findings.add('non-basic HTML elements')
        for name, value in node.attrs.items():
            if node.name == 'a' and name == 'href' and isinstance(value, str):
                try:
                    https_url(value)
                except AppError:
                    findings.add('non-approved link syntax')
            elif name not in {'class', 'title', 'id'}:
                findings.add('non-basic HTML attributes')
    if soup.find(string=lambda value: isinstance(value, Comment)) or '[' in raw:
        findings.add('comments or possible WordPress shortcode syntax')
    return sorted(findings)


def inspect_backup(job: Path) -> list[str]:
    _, raw = _backup(job)
    return inspect_original(raw)


def replace(wp: WordPress, job: Path):
    metadata, raw = _original(wp, job)
    post = wp.get_post(metadata['post_id'])
    new = render(job)
    current = post.get('content', {}).get('raw')
    if current == new:
        return post
    if current != raw or post.get('title', {}).get('raw') != metadata['title']:
        raise AppError('Legacy post has changed since backup; refusing to overwrite.')
    fresh = wp.get_post(metadata['post_id'])
    if not same_revision(post, fresh):
        raise AppError('Legacy post changed during preflight; refusing to overwrite.')
    result = wp.request('POST', f"posts/{metadata['post_id']}", json={'content': new})
    if (positive_id(result.get('id')) != metadata['post_id'] or
            result.get('content', {}).get('raw') != new or
            result.get('title', {}).get('raw') != metadata['title'] or
            result.get('status') != fresh.get('status')):
        raise AppError('Legacy update not verified; inspect WordPress.')
    return result


def restore(wp: WordPress, job: Path, *, acknowledge_original_html: bool = False):
    metadata, raw = _original(wp, job)
    if not acknowledge_original_html:
        raise AppError('Review the original HTML and explicitly acknowledge restoration risk.')
    post = wp.get_post(metadata['post_id'])
    current = post.get('content', {}).get('raw')
    if current == raw:
        return post
    if current != render(job) or post.get('title', {}).get('raw') != metadata['title']:
        raise AppError('Legacy content changed after migration; refusing to restore over newer edits.')
    fresh = wp.get_post(metadata['post_id'])
    if not same_revision(post, fresh):
        raise AppError('Legacy post changed during preflight; refusing to restore.')
    result = wp.request('POST', f"posts/{metadata['post_id']}", json={'content': raw})
    if (positive_id(result.get('id')) != metadata['post_id'] or
            result.get('content', {}).get('raw') != raw or
            result.get('title', {}).get('raw') != metadata['title'] or
            result.get('status') != fresh.get('status')):
        raise AppError('Restoration not verified.')
    return result
