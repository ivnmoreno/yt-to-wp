"""Verify the lightweight credential guard without using real credentials."""

import subprocess
import sys
from pathlib import Path


SCAN = Path(__file__).resolve().parents[1] / 'scripts' / 'check_secrets.py'


def test_credential_scan(tmp_path):
    subprocess.run(['git', 'init', '-q'], cwd=tmp_path, check=True)
    (tmp_path / '.env.example').write_text('LLM_API_KEY=\n', encoding='utf-8')
    subprocess.run(['git', 'add', '.env.example'], cwd=tmp_path, check=True)
    assert subprocess.run([sys.executable, str(SCAN)], cwd=tmp_path).returncode == 0
    dummy = 'gsk_' + 'X' * 40
    (tmp_path / 'old.py').write_text(f'key = {dummy!r}\n', encoding='utf-8')
    (tmp_path / '.env').write_text('LLM_API_KEY=placeholder\n', encoding='utf-8')
    subprocess.run(['git', 'add', '.env', 'old.py'], cwd=tmp_path, check=True)
    result = subprocess.run([sys.executable, str(SCAN)], cwd=tmp_path, capture_output=True, text=True)
    assert result.returncode == 1
    assert 'old.py' in result.stderr and '.env' in result.stderr
    assert dummy not in result.stderr and dummy not in result.stdout


def test_google_oauth_scan_checks_index_and_redacts_values(tmp_path):
    subprocess.run(['git', 'init', '-q'], cwd=tmp_path, check=True)
    dummy = 'GOC' + 'SPX-' + 'X' * 28
    secret_file = tmp_path / 'settings.txt'
    secret_file.write_text(dummy, encoding='utf-8')
    subprocess.run(['git', 'add', 'settings.txt'], cwd=tmp_path, check=True)
    secret_file.write_text('clean working copy', encoding='utf-8')
    result = subprocess.run(
        [sys.executable, str(SCAN)], cwd=tmp_path, capture_output=True, text=True
    )
    assert result.returncode == 1
    assert 'settings.txt' in result.stderr
    assert dummy not in result.stderr + result.stdout
    subprocess.run(['git', 'add', 'settings.txt'], cwd=tmp_path, check=True)
    assert subprocess.run([sys.executable, str(SCAN)], cwd=tmp_path).returncode == 0


def test_google_private_filenames(tmp_path):
    subprocess.run(['git', 'init', '-q'], cwd=tmp_path, check=True)
    names = [
        'client_secret_example.apps.googleusercontent.com.json',
        'credentials.json',
        'token.json',
    ]
    for name in names:
        (tmp_path / name).write_text('{}', encoding='utf-8')
    subprocess.run(['git', 'add', '.'], cwd=tmp_path, check=True)
    result = subprocess.run(
        [sys.executable, str(SCAN)], cwd=tmp_path, capture_output=True, text=True
    )
    assert result.returncode == 1
    assert all(name in result.stderr for name in names)


def test_additional_credentials(tmp_path):
    subprocess.run(['git', 'init', '-q'], cwd=tmp_path, check=True)
    secret = 'synthetic-' + 'X' * 24
    examples = {
        'settings.py': ('WORDPRESS_APP_' + 'PASSWORD = ' + repr(secret)).encode(),
        'oauth-data.txt': ('{"refresh_' + 'token": ' + '"' + secret + '"}').encode(),
        'token.pickle': b'cache',
        'service_account_demo.json': b'{}',
        'config.txt': ('TOGETHER_' + 'API_KEY=' + secret).encode(),
        'image.bin': b'\x00' + ('gsk_' + 'X' * 40).encode(),
    }
    for name, value in examples.items():
        (tmp_path / name).write_bytes(value)
    subprocess.run(['git', 'add', '.'], cwd=tmp_path, check=True)
    result = subprocess.run([sys.executable, str(SCAN)], cwd=tmp_path,
                            capture_output=True, text=True)
    assert result.returncode == 1
    assert all(name in result.stderr for name in examples)
    assert secret not in result.stderr + result.stdout
    assert ('gsk_' + 'X' * 40) not in result.stderr + result.stdout
