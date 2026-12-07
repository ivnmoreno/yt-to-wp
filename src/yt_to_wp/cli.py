"""Command line interface. Remote writes are explicit and fail closed."""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

from . import __version__, legacy
from .core import AppError, LEVELS, Settings, atomic_write, read_text
from .lesson import generation_prompt, load_lesson
from .providers import HTTP, facebook_scrape, generate
from .render import render, render_preview
from .source import prepare, video_id
from .wordpress import WordPress, receipt, write_lock


def parser():
    p = argparse.ArgumentParser(prog='yt-to-wp', description=__doc__)
    p.add_argument('--version', action='version', version=__version__)
    p.add_argument('--env-file', type=Path, default=Path('.env'))
    p.add_argument('--state', type=Path, default=Path.home() / '.yt-to-wp' / 'state.sqlite3',
                   help='Shared local lock and audit database; use the same path for all jobs.')
    sub = p.add_subparsers(dest='command', required=True)
    a = sub.add_parser('prepare', help='Create isolated source snapshot from YouTube or local transcript')
    a.add_argument('url')
    a.add_argument('job', type=Path)
    a.add_argument('--level', choices=LEVELS, default='B2')
    a.add_argument('--transcript', type=Path)
    a.add_argument('--title')
    a = sub.add_parser('batch-prepare', help='Prepare queue of URLs, without changing original queue')
    a.add_argument('queue', type=Path)
    a.add_argument('workspace', type=Path)
    a.add_argument('--level', choices=LEVELS, default='B2')
    a = sub.add_parser('batch-build', help='Generate, validate and preview prepared jobs; never publish')
    a.add_argument('workspace', type=Path)
    for name in ('prompt', 'generate', 'validate', 'render', 'draft', 'publish', 'social', 'legacy-replace', 'legacy-restore', 'legacy-inspect'):
        a = sub.add_parser(name)
        a.add_argument('job', type=Path)
        if name == 'draft':
            images = a.add_mutually_exclusive_group()
            images.add_argument('--generate-image', action='store_true')
            images.add_argument('--image', type=Path)
        if name in ('publish', 'legacy-replace', 'legacy-restore'):
            a.add_argument('--confirm', required=True, action='store_true', help='Explicitly authorize remote change')
        if name == 'legacy-restore':
            a.add_argument('--acknowledge-original-html', required=True, action='store_true',
                           help='Accept risk of restoring raw, unsanitized historical HTML')
    a = sub.add_parser('legacy-list')
    a.add_argument('category', type=int)
    a.add_argument('--limit', type=int, default=100)
    a = sub.add_parser('legacy-prepare')
    a.add_argument('post_id', type=int)
    a.add_argument('job', type=Path)
    a.add_argument('--level', choices=LEVELS, default='B2')
    a.add_argument('--transcript', type=Path)
    a.add_argument('--use-summary', action='store_true', help='Use legacy summary instead of original transcript (weaker provenance)')
    return p


def _batch(args):
    failed = False
    for number, line in enumerate(read_text(args.queue).splitlines(), 1):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        try:
            identifier = video_id(line)
            job = args.workspace / f'{identifier}-{args.level}'
            if job.exists():
                from .lesson import load_source
                source, _ = load_source(job)
                if source['video_id'] != identifier or source['level'] != args.level:
                    raise AppError('Existing job identity mismatch.')
                print(f'SKIP {number}: prepared')
            else:
                prepare(identifier, args.level, job)
                print(f'OK {number}: prepared')
        except (AppError, OSError):
            print(f'FAIL queue line {number}', file=sys.stderr)
            failed = True
    return int(failed)


def main(argv=None):
    args = parser().parse_args(argv)
    http = None
    try:
        command = args.command
        if command == 'prepare':
            prepare(args.url, args.level, args.job, args.transcript, args.title)
        elif command == 'batch-prepare':
            return _batch(args)
        elif command == 'prompt':
            atomic_write(args.job / 'generation-prompt.txt', generation_prompt(args.job))
        elif command == 'validate':
            load_lesson(args.job)
        elif command == 'render':
            render_preview(args.job)
        elif command == 'legacy-inspect':
            findings = legacy.inspect_backup(args.job)
            print(json.dumps({'review_required': True, 'review_hints': findings}))
        else:
            settings = Settings(args.env_file)
            http = HTTP()
            if command == 'batch-build':
                if not args.workspace.is_dir():
                    raise AppError('Workspace directory does not exist.')
                jobs = sorted(p for p in args.workspace.iterdir() if p.is_dir() and (p / 'source.json').is_file())
                if not jobs:
                    raise AppError('No prepared jobs in workspace.')
                failed = False
                for number, job in enumerate(jobs, 1):
                    try:
                        if not (job / 'lesson.json').exists():
                            generate(job, settings, http)
                        render_preview(job)
                        print(f'OK job {number}: preview ready')
                    except (AppError, OSError):
                        print(f'FAIL job {number}', file=sys.stderr)
                        failed = True
                return int(failed)
            elif command == 'generate':
                generate(args.job, settings, http)
            else:
                wp = WordPress(settings, http)
                if command == 'legacy-list':
                    print(json.dumps(wp.list_posts(args.category, args.limit), ensure_ascii=False))
                    return 0
                if command == 'legacy-prepare':
                    legacy.snapshot(wp, args.post_id, args.job, args.level, args.transcript, args.use_summary)
                elif command == 'social':
                    lesson = load_lesson(args.job)
                    from .wordpress import slug_for
                    post = wp.find('posts', slug_for(lesson))
                    if not post or post.get('status') != 'publish':
                        raise AppError('A published matching post is required.')
                    wp._verify(post, lesson, render(args.job))
                    facebook_scrape(wp.verify_public_url(post['link']), settings, http)
                else:
                    with write_lock(args.state, command):
                        if command == 'draft':
                            raw = None
                            if args.image:
                                with args.image.open('rb') as handle:
                                    raw = handle.read(16_000_001)
                            post = wp.draft(args.job, raw, args.generate_image)
                        elif command == 'publish':
                            post = wp.publish(args.job)
                        elif command == 'legacy-replace':
                            post = legacy.replace(wp, args.job)
                        else:
                            post = legacy.restore(wp, args.job, acknowledge_original_html=args.acknowledge_original_html)
                        receipt(args.job, post)
                        print(f"WordPress post {post['id']}: {post.get('status', 'updated')}")
        print(f'OK: {command}')
        return 0
    except AppError as error:
        print(f'ERROR: {error}', file=sys.stderr)
    except (OSError, sqlite3.Error, KeyError, TypeError, AttributeError, ValueError, RecursionError):
        # Do not echo arbitrary paths, input, server bodies, or configuration values.
        print('ERROR: Invalid input, local state, or provider response; inspect configuration and job files.', file=sys.stderr)
    finally:
        if http:
            http.close()
    return 1
