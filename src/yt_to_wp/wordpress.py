"""Explicit draft/publish lifecycle, stable remote identity and local write serialization."""
from __future__ import annotations

import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from .core import AppError, Settings, https_url, sha256, trusted_endpoint, write_json
from .lesson import load_lesson
from .providers import HTTP, generate_image, safe_png
from .render import render


def positive_id(value) -> int:
    if type(value) is not int or value <= 0:
        raise AppError('Invalid WordPress object ID.')
    return value


def same_revision(before: dict, after: dict) -> bool:
    """Best-effort preflight; WordPress offers no atomic conditional write."""
    return all(before.get(key) == after.get(key)
               for key in ('id', 'slug', 'status', 'modified_gmt', 'title', 'content'))


def slug_for(lesson: dict) -> str:
    # WP lowercases slugs; hash retains case-sensitive source identity.
    return 'ytwp-' + sha256(lesson['video_id'])[:24] + '-' + lesson['level'].lower()


@contextmanager
def write_lock(state: Path, action: str):
    """All local remote mutations share a SQLite write lock; no write replay."""
    state.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    con = sqlite3.connect(state, timeout=15)
    try:
        con.execute('CREATE TABLE IF NOT EXISTS audit (time TEXT, action TEXT, result TEXT)')
        con.commit()
        con.execute('BEGIN IMMEDIATE')
        try:
            yield
        except BaseException:
            con.execute('INSERT INTO audit VALUES (?, ?, ?)',
                        (datetime.now(timezone.utc).isoformat(), action, 'failed_or_unknown'))
            con.commit()
            raise
        else:
            con.execute('INSERT INTO audit VALUES (?, ?, ?)',
                        (datetime.now(timezone.utc).isoformat(), action, 'completed'))
            con.commit()
    finally:
        con.close()


class WordPress:
    def __init__(self, settings: Settings, http: HTTP):
        self.settings = settings
        self.http = http
        self.base = trusted_endpoint(settings.require('WORDPRESS_URL'),
                                     settings.require('WORDPRESS_TRUSTED_ORIGIN'))
        if not self.base.endswith('/wp-json/wp/v2'):
            raise AppError('WORDPRESS_URL must end in /wp-json/wp/v2.')
        self.auth = (settings.require('WORDPRESS_USERNAME'), settings.require('WORDPRESS_APP_PASSWORD'))

    def request(self, method, route, **kwargs):
        return self.http.json(method, self.base + '/' + route, auth=self.auth, **kwargs)

    def get_post(self, post_id: int) -> dict:
        result = self.request('GET', f'posts/{positive_id(post_id)}', params={'context': 'edit'})
        if not isinstance(result, dict) or positive_id(result.get('id')) != post_id:
            raise AppError('Unexpected WordPress post response.')
        return result

    def find(self, collection: str, slug: str) -> dict | None:
        if collection not in ('posts', 'media'):
            raise AppError('Invalid collection.')
        params = {'slug': slug, 'context': 'edit', 'per_page': 100}
        if collection == 'posts':
            params['status'] = 'any'
        result = self.request('GET', collection, params=params)
        if not isinstance(result, list) or len(result) > 1:
            raise AppError('Ambiguous remote identity.')
        if not result:
            return None
        if not isinstance(result[0], dict) or result[0].get('slug') != slug:
            raise AppError('Unexpected remote slug.')
        positive_id(result[0].get('id'))
        return result[0]

    def list_posts(self, category: int, limit: int):
        positive_id(category)
        if not 1 <= limit <= 10000:
            raise AppError('Limit must be 1–10000.')
        output = []
        for page in range(1, (limit + 99) // 100 + 1):
            result, headers = self.http.request('GET', self.base + '/posts', auth=self.auth,
                params={'categories': category, 'context': 'edit', 'per_page': 100,
                        'page': page, 'orderby': 'id', 'order': 'asc', '_fields': 'id,title,slug,status,link'})
            if not isinstance(result, list):
                raise AppError('Invalid WordPress listing.')
            output.extend(result)
            total = next((v for k, v in headers.items() if k.lower() == 'x-wp-totalpages'), None)
            if len(result) < 100 or (total and total.isdigit() and page >= int(total)):
                break
        return output[:limit]

    def media(self, lesson, png: bytes | None = None, *, generate: bool = False) -> int:
        slug = 'ytwp-image-' + sha256(lesson['video_id'])[:24]
        existing = self.find('media', slug)
        if existing:
            if existing.get('mime_type') != 'image/png':
                raise AppError('Existing media is not the expected PNG.')
            return positive_id(existing['id'])
        if png is None and not generate:
            fallback = self.settings.integer('WORDPRESS_FALLBACK_MEDIA_ID')
            if fallback:
                item = self.request('GET', f'media/{fallback}')
                if item.get('id') != fallback or item.get('media_type') != 'image':
                    raise AppError('Configured fallback is not an existing image.')
            return fallback
        if png is None:
            png = generate_image(lesson['image_prompt'], self.settings, self.http)
        else:
            png = safe_png(png)
        item = self.request('POST', 'media', params={'slug': slug, 'title': lesson['title'],
                            'alt_text': 'Illustration for ' + lesson['title']},
                            headers={'Content-Type': 'image/png',
                                     'Content-Disposition': f'attachment; filename="{slug}.png"'}, data=png)
        media_id = positive_id(item.get('id'))
        if item.get('slug') != slug:
            raise AppError('WordPress changed the media slug; inspect remote media before retrying.')
        # Separate metadata mutation, no repeated generation or upload on failure.
        self.request('POST', f'media/{media_id}', json={'title': lesson['title'],
                     'alt_text': 'Illustration for ' + lesson['title']})
        return media_id

    def categories(self):
        value = self.settings.get('WORDPRESS_CATEGORY_IDS')
        if not value:
            return []
        if not re.fullmatch(r'[1-9][0-9]*(?:\s*,\s*[1-9][0-9]*)*', value):
            raise AppError('Invalid WORDPRESS_CATEGORY_IDS.')
        return list(dict.fromkeys(int(n) for n in value.split(',')))

    def _verify(self, post: dict, lesson, html: str):
        title = f"[{lesson['level']}] {lesson['title']}"
        if (post.get('slug') != slug_for(lesson) or post.get('title', {}).get('raw') != title
                or post.get('content', {}).get('raw') != html):
            raise AppError('Remote content differs from validated local lesson. Inspect it; refusing to overwrite or publish.')
        return positive_id(post.get('id'))

    def draft(self, job: Path, png: bytes | None = None, generate: bool = False):
        lesson = load_lesson(job)
        html = render(job)
        slug = slug_for(lesson)
        existing = self.find('posts', slug)
        if existing:
            self._verify(existing, lesson, html)
            return existing
        # Pre-migration posts did not have stable slugs. Detect matching title in the first search page.
        title = f"[{lesson['level']}] {lesson['title']}"
        if any(c in title for c in '<>\r\n'):
            raise AppError('WordPress titles must be plain single-line text.')
        matches = self.request('GET', 'posts', params={'search': title, 'context': 'edit', 'status': 'any', 'per_page': 100})
        if not isinstance(matches, list):
            raise AppError('Invalid duplicate search response.')
        if any(p.get('title', {}).get('raw') == title for p in matches):
            raise AppError('A legacy post has the same title. Use legacy migration instead of creating another.')
        payload = {'title': title, 'content': html, 'slug': slug, 'status': 'draft',
                   'featured_media': self.media(lesson, png, generate=generate)}
        if categories := self.categories():
            payload['categories'] = categories
        post = self.request('POST', 'posts', json=payload)
        self._verify(post, lesson, html)
        if post.get('status') != 'draft':
            raise AppError('Unexpected remote post status.')
        return post

    def publish(self, job: Path):
        lesson = load_lesson(job)
        existing = self.find('posts', slug_for(lesson))
        if not existing:
            raise AppError('No matching draft. Create and review a draft first.')
        html = render(job)
        post_id = self._verify(existing, lesson, html)
        if existing.get('status') == 'publish':
            return existing
        if existing.get('status') != 'draft':
            raise AppError('Only a matching draft may be published.')
        fresh = self.get_post(post_id)
        self._verify(fresh, lesson, html)
        if not same_revision(existing, fresh):
            raise AppError('Draft revision changed; refusing to publish.')
        post = self.request('POST', f'posts/{post_id}', json={'status': 'publish'})
        if self._verify(post, lesson, html) != post_id:
            raise AppError('Unexpected publication identity; inspect WordPress.')
        if post.get('status') != 'publish':
            raise AppError('Publication not confirmed.')
        return post

    def verify_public_url(self, url: str):
        url = https_url(url)
        site, link = urlsplit(self.base), urlsplit(url)
        if (site.hostname, site.port or 443) != (link.hostname, link.port or 443):
            raise AppError('Social refresh must target the configured WordPress host.')
        return url


def receipt(job: Path, post: dict):
    write_json(job / 'wordpress-receipt.json', {k: post.get(k) for k in ('id', 'slug', 'status', 'link')})
