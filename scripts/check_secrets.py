"""Fail CI on tracked dotenv secrets and recognizable Groq keys; never print values."""

import os
import subprocess
import sys
from pathlib import PurePath


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(['git', *args], capture_output=True, check=False)


def main() -> int:
    tracked = git('ls-files', '-z')
    if tracked.returncode:
        print('Credential scan could not enumerate tracked files.', file=sys.stderr)
        return 2
    dotenv_files = []
    for raw_path in tracked.stdout.split(b'\0'):
        if not raw_path:
            continue
        path = os.fsdecode(raw_path)
        name = PurePath(path).name
        if (name == '.env' or name.startswith('.env.')) and name != '.env.example':
            dotenv_files.append(path)
    matches = git('grep', '-I', '-l', '-z', '-E', r'gsk_[[:alnum:]_-]{20,}', '--')
    if matches.returncode not in (0, 1):
        print('Credential pattern scan failed.', file=sys.stderr)
        return 2
    paths = sorted(set(dotenv_files) | {os.fsdecode(p) for p in matches.stdout.split(b'\0') if p})
    if paths:
        for path in paths:
            print(f'Potential tracked credential: {path!r}', file=sys.stderr)
        return 1
    print('PASS: no tracked private dotenv files or recognizable Groq keys.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
