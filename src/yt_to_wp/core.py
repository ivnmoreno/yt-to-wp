"""Bounded local I/O, strict JSON and configuration."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import dotenv_values

MAX_TEXT = 2_000_000
LEVELS = ('A1', 'A2', 'B1', 'B2', 'C1', 'C2')


class AppError(Exception):
    """Safe, actionable application error; never contains provider response bodies."""


def read_text(path: Path, limit: int = MAX_TEXT) -> str:
    with path.open('rb') as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise AppError('Input exceeds size limit.')
    try:
        return data.decode('utf-8-sig')
    except UnicodeError:
        raise AppError('Input must be UTF-8.') from None


def atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix='.writing-')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def unique_write(path: Path, text: str) -> None:
    """Never overwrite a source snapshot or backup."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())


def parse_json(text: str):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise AppError('Duplicate JSON object key.')
            result[key] = value
        return result
    def reject_constant(_):
        raise AppError('Non-finite JSON value.')
    if len(text) > MAX_TEXT:
        raise AppError('JSON exceeds size limit.')
    try:
        result = json.loads(text, object_pairs_hook=pairs, parse_constant=reject_constant)
        pending = [(result, 0)]
        while pending:
            item, depth = pending.pop()
            if depth > 32:
                raise AppError("JSON nesting exceeds limit.")
            if isinstance(item, dict):
                pending.extend((v, depth + 1) for v in item.values())
            elif isinstance(item, list):
                pending.extend((v, depth + 1) for v in item)
        return result
    except (ValueError, RecursionError):
        raise AppError('Invalid JSON.') from None


def write_json(path: Path, value) -> None:
    atomic_write(path, json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def https_url(value: str) -> str:
    try:
        parsed = urlsplit(value)
        if (parsed.scheme != 'https' or not parsed.hostname or parsed.username or
                parsed.password or parsed.query or parsed.fragment or
                any(c.isspace() or ord(c) < 32 for c in value) or '\\' in value):
            raise ValueError
        _ = parsed.port
    except ValueError:
        raise AppError('Expected an HTTPS URL without credentials, query or fragment.') from None
    return value.rstrip('/')


class Settings:
    """Explicit dotenv path; process environment wins; never repr secrets."""
    def __init__(self, path: Path = Path('.env')):
        self._values = {**dotenv_values(path, interpolate=False), **os.environ}

    def get(self, key: str, default: str = '') -> str:
        return self._values.get(key) or default

    def require(self, key: str) -> str:
        value = self.get(key)
        if not value.strip() or '\n' in value or '\r' in value:
            raise AppError(f'Missing or invalid configuration: {key}.')
        return value

    def integer(self, key: str, default: int = 0) -> int:
        value = self.get(key, str(default))
        if not re.fullmatch(r'[0-9]{1,10}', value):
            raise AppError(f'Invalid integer configuration: {key}.')
        return int(value)
