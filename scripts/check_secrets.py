"""Fail closed on common private filenames and secret patterns in the Git index.

Supplement with Gitleaks; this is intentionally not an entropy scanner.
"""

import os
import subprocess
import sys
from pathlib import PurePath

# Split signatures in source and construct synthetic tests rather than commit example secrets.
KEY_NAMES = ('WORDPRESS_APP_PASSWORD|LLM_API_KEY|TOGETHER_API_KEY|FB_ACCESS_TOKEN|'
             'GROQ_API_KEY|OPENAI_API_KEY|GOOGLE_API_KEY|GITHUB_TOKEN|'
             'client_secret|refresh_token|access_token|private_key')
ASSIGNMENT = r"""^[[:space:]]*(export[[:space:]]+)?["']?(""" + KEY_NAMES + r""")["']?[[:space:]]*[:=][[:space:]]*"""
PATTERNS = (
    r'gsk_[[:alnum:]_-]{20,}|GOCSPX-[[:alnum:]_-]{20,}|'
    r'AIza[[:alnum:]_-]{35}|gh[pousr]_[[:alnum:]_]{30,}|'
    r'github_pat_[[:alnum:]_]{30,}|-----BEGIN ([A-Z]+ )?PRIVATE KEY-----',
    # Match literal assignments and JSON values; empty environment templates are allowed.
    ASSIGNMENT + r"'[^'[:space:]][^']*'",
    ASSIGNMENT + r'"[^"[:space:]][^"]*"',
    ASSIGNMENT + r"""[^"'[:space:]#$][^[:space:]]*""",
    r'"(' + KEY_NAMES + r')"[[:space:]]*:[[:space:]]*"[^"[:space:]][^"]*"',
)


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(['git', *args], capture_output=True, check=False)  # no shell


def private_filename(path: str) -> bool:
    parts = PurePath(path).parts
    name = parts[-1].lower()
    return (
        ((name == '.env' or name.startswith('.env.')) and name != '.env.example')
        or name in {'.envrc', '.netrc', 'cookies.txt', 'credentials.json'}
        or (name.startswith(('client_secret', 'service_account', 'service-account', 'oauth'))
            and name.endswith('.json'))
        or (name.startswith('token') and name.endswith(('.json', '.pickle', '.pkl')))
        or name.endswith(('.pem', '.key', '.p12', '.pfx', '.jks', '.keystore', '.secret', '.secrets'))
        or any(part.lower() in {'secrets', 'credentials', 'private', 'backups', 'jobs'}
               for part in parts[:-1])
    )


def main() -> int:
    tracked = git('ls-files', '-z')
    if tracked.returncode:
        print('Credential scan could not enumerate tracked files.', file=sys.stderr)
        return 2
    private_files = {os.fsdecode(path) for path in tracked.stdout.split(b'\0')
                     if path and private_filename(os.fsdecode(path))}
    # -a includes binary blobs; -l outputs paths only, never matched secret values.
    matches = git('grep', '--cached', '-a', '-i', '-l', '-z', '-E',
                  *(arg for pattern in PATTERNS for arg in ('-e', pattern)), '--')
    if matches.returncode not in (0, 1):
        print('Credential pattern scan failed.', file=sys.stderr)
        return 2
    paths = sorted(private_files | {os.fsdecode(p) for p in matches.stdout.split(b'\0') if p})
    if paths:
        for path in paths:
            print(f'Potential tracked credential: {path!r}', file=sys.stderr)
        return 1
    print('PASS: no known private credential filenames or recognized secret patterns in index.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
