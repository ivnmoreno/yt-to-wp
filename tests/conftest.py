import os
import shutil
from pathlib import Path

import pytest
import requests


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    # Never use the operator's exported service configuration during tests.
    for key in list(os.environ):
        if key.startswith(('WORDPRESS_', 'LLM_', 'TOGETHER_', 'FB_')):
            monkeypatch.delenv(key, raising=False)
    def blocked(*args, **kwargs):
        raise AssertionError('Live HTTP forbidden in tests')
    monkeypatch.setattr(requests.sessions.Session, 'request', blocked)


@pytest.fixture
def job(tmp_path):
    path = tmp_path / 'job'
    shutil.copytree(Path(__file__).parents[1] / 'examples' / 'offline-job', path)
    return path
