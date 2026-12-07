"""YouTube identifiers, caption ingestion and isolated source snapshots."""
from __future__ import annotations

import html
import os
import re
import signal
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from .core import AppError, LEVELS, MAX_TEXT, read_text, sha256, unique_write, write_json

ID = re.compile(r'[A-Za-z0-9_-]{11}\Z')


def video_id(value: str) -> str:
    if ID.fullmatch(value):
        return value
    try:
        p = urlsplit(value)
        if (p.scheme != 'https' or p.username is not None or p.password is not None
                or p.port not in (None, 443)
                or any(c.isspace() or ord(c) < 32 for c in value) or '\\' in value):
            raise ValueError
        host = p.hostname
        segments = p.path.strip('/').split('/')
        if host == 'youtu.be' and len(segments) == 1:
            result = segments[0]
        elif host in {'youtube.com', 'www.youtube.com', 'm.youtube.com', 'music.youtube.com'}:
            if p.path == '/watch':
                values = parse_qs(p.query).get('v', [])
                result = values[0] if len(values) == 1 else ''
            elif len(segments) == 2 and segments[0] in {'shorts', 'embed', 'live', 'v'}:
                result = segments[1]
            else:
                result = ''
        else:
            result = ''
        if ID.fullmatch(result):
            return result
    except ValueError:
        pass
    raise AppError('Invalid YouTube video ID or HTTPS YouTube URL.')


def canonical_url(identifier: str) -> str:
    return 'https://www.youtube.com/watch?v=' + video_id(identifier)


def clean_vtt(value: str) -> str:
    lines = []
    for block in re.split(r'\r?\n\s*\r?\n', value.strip()):
        parts = block.splitlines()
        if not parts or parts[0].startswith(('NOTE', 'STYLE', 'REGION')):
            continue
        for i, line in enumerate(parts):
            if re.match(r'^\s*\d[\d:.]+\s+-->\s+\d', line):
                for raw in parts[i + 1:]:
                    cleaned = ' '.join(html.unescape(re.sub(r'<[^>]*>', '', raw)).split())
                    if cleaned and (not lines or lines[-1] != cleaned):
                        lines.append(cleaned)
                break
    if not lines:
        raise AppError('No usable WebVTT cues found.')
    return '\n'.join(lines)


# Bound output, individual files and total temporary storage. POSIX adds a
# kernel-enforced per-file limit; polling is best-effort for aggregate storage.
YT_TIMEOUT = 120
YT_FILE_LIMIT = MAX_TEXT
YT_DIRECTORY_LIMIT = 16_000_000
YT_MAX_FILES = 64


def _workspace_size(directory: Path) -> int:
    total = count = 0
    pending = [directory]
    while pending:
        with os.scandir(pending.pop()) as entries:
            for entry in entries:
                count += 1
                if count > YT_MAX_FILES:
                    raise AppError('Caption download exceeded resource limits.')
                info = entry.stat(follow_symlinks=False)
                if stat.S_ISLNK(info.st_mode):
                    raise AppError('Unexpected symbolic link in caption workspace.')
                if stat.S_ISDIR(info.st_mode):
                    pending.append(Path(entry.path))
                    continue
                if not stat.S_ISREG(info.st_mode):
                    raise AppError('Unexpected non-regular file in caption workspace.')
                total += info.st_size
                if info.st_size > YT_FILE_LIMIT or total > YT_DIRECTORY_LIMIT:
                    raise AppError('Caption download exceeded resource limits.')
    return total


def _stop(process):
    if process.poll() is None:
        try:
            if os.name == 'posix':
                os.killpg(process.pid, signal.SIGKILL)
            else:
                process.kill()
        except ProcessLookupError:
            pass
        process.wait()


def _yt(args: list[str], identifier: str, directory: Path) -> str:
    # Isolated Python invocation, no shell, user config, plugins or inherited secrets.
    env = {k: v for k, v in os.environ.items() if k in
           {'PATH', 'LANG', 'LC_ALL', 'SYSTEMROOT', 'WINDIR', 'SSL_CERT_FILE', 'SSL_CERT_DIR'}}
    env['HOME'] = str(directory)
    env['USERPROFILE'] = str(directory)
    env['TMPDIR'] = env['TEMP'] = env['TMP'] = str(directory)
    # Use a small launcher instead of preexec_fn (unsafe in threaded processes).
    launcher = 'import runpy; runpy.run_module("yt_dlp", run_name="__main__")'
    if os.name == 'posix':
        launcher = ('import resource; '
                    f'resource.setrlimit(resource.RLIMIT_FSIZE, ({YT_FILE_LIMIT}, {YT_FILE_LIMIT})); '
                    + launcher)
    command = [sys.executable, '-I', '-c', launcher, '--ignore-config', '--no-plugin-dirs',
               '--no-playlist', '--no-cache-dir', '--socket-timeout', '20', '--retries', '1',
               *args, '--', canonical_url(identifier)]
    try:
        with tempfile.TemporaryFile(dir=directory) as output:
            with subprocess.Popen(command, cwd=directory, env=env, stdout=output,
                                  stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL,
                                  start_new_session=(os.name == 'posix')) as process:
                deadline = time.monotonic() + YT_TIMEOUT
                try:
                    while True:
                        if (os.fstat(output.fileno()).st_size > YT_FILE_LIMIT or
                                _workspace_size(directory) > YT_DIRECTORY_LIMIT):
                            raise AppError('Caption download exceeded resource limits.')
                        status = process.poll()
                        if status is not None:
                            break
                        if time.monotonic() >= deadline:
                            raise AppError('Caption download timed out.')
                        time.sleep(0.05)
                    if status:
                        raise AppError('yt-dlp failed; install the youtube extra or supply a transcript.')
                    # Check again after exit; subprocess output is never buffered without a cap.
                    _workspace_size(directory)
                    output.seek(0)
                    data = output.read(YT_FILE_LIMIT + 1)
                    if len(data) > YT_FILE_LIMIT:
                        raise AppError('Caption output exceeded resource limits.')
                    return data.decode('utf-8').strip()
                finally:
                    _stop(process)
    except (OSError, UnicodeError, subprocess.SubprocessError):
        raise AppError('yt-dlp failed or timed out; install the youtube extra or supply a transcript.') from None


def download(identifier: str) -> tuple[str, str, str]:
    identifier = video_id(identifier)
    with tempfile.TemporaryDirectory(prefix='yt-to-wp-') as name:
        directory = Path(name)
        for mode, langs in [('--write-subs', 'en,en-US,en-GB'),
                            ('--write-auto-subs', 'en-orig'), ('--write-auto-subs', 'en.*')]:
            try:
                _yt([mode, '--sub-langs', langs, '--sub-format', 'vtt', '--skip-download',
                     '-o', 'caption.%(ext)s'], identifier, directory)
                for candidate in sorted(directory.glob('caption.*.vtt')):
                    try:
                        raw = read_text(candidate)
                        transcript = clean_vtt(raw)
                    except AppError:
                        continue
                    title = _yt(['--skip-download', '--get-title'], identifier, directory)
                    if not title:
                        raise AppError('Video title is empty.')
                    return title, transcript, raw
            except AppError:
                continue
            finally:
                for candidate in directory.glob('caption.*.vtt'):
                    candidate.unlink()
    raise AppError('No usable English subtitles found; supply a local transcript instead.')


def prepare(url: str, level: str, job: Path, transcript_path: Path | None = None,
            title: str | None = None) -> None:
    identifier = video_id(url)
    if level not in LEVELS:
        raise AppError('Invalid CEFR level.')
    if job.exists():
        raise AppError('Job directory already exists; choose a new directory.')
    raw = None
    if transcript_path:
        text = read_text(transcript_path)
        if transcript_path.suffix.lower() == '.vtt':
            raw, text = text, clean_vtt(text)
        if not title:
            raise AppError('A source title is required with a local transcript.')
    else:
        title, text, raw = download(identifier)
    if not text.strip() or len(text) > 200_000 or not title or len(title) > 500:
        raise AppError('Source title or transcript is empty or outside limits.')
    job.mkdir(mode=0o700, parents=True, exist_ok=False)
    unique_write(job / 'transcript.txt', text)
    if raw is not None:
        unique_write(job / 'captions.vtt', raw)
    write_json(job / 'source.json', {'video_id': identifier, 'title': title, 'level': level,
                                    'url': canonical_url(identifier), 'sha256': sha256(text)})
