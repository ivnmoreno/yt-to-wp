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
