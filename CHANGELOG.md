# Changelog

## 0.2.2 — Security hardening

- Raise dependency floors for Pillow, Requests, python-dotenv and optional yt-dlp; add security tooling extra and instructions for hash-pinned deployment locks.
- Expand staged credential scanning (including binary blobs), private file exclusions and synthetic regression cases; add Gitleaks, Bandit, pip-audit, Dependabot and least-privilege pinned GitHub Actions.
- Reject non-finite and duplicate JSON values in both local and provider inputs; require approved credential destinations.
- Add revision preflight and response identity checks for WordPress mutations; add offline legacy HTML inspection and separate restoration acknowledgment.
- Limit caption subprocess output and temporary workspace, disable plugin discovery and use POSIX per-file limits.
- Preserve lesson schema, rendering and draft-first workflow. Upgrade configuration as described in `docs/migration.md`.
- Full online dependency resolution, external security tooling and GitHub CI remain release gates. See `docs/verification.md` for the actual verification evidence.

## 0.2.1 — CI and credential guard

- Split compound semicolon statements in source and tests; remove unused import.
- Run Ruff against the entire repository, including any retained legacy scripts.
- Add a tracked dotenv and Groq-key pattern scan with regression test.
- No change to lesson generation or publishing behavior.
- Ruff execution remains pending in an environment with Ruff installed.

## 0.2.0 — Modernized baseline

- Replaced ad hoc scripts with installable Python package and CLI.
- Removed embedded credentials and private historical artifacts; added `.env.example` and configuration boundary.
- Added source validation, isolated caption extraction, versioned lesson JSON, structural and consistency validation, deterministic escaped templates and local interactive previews.
- Added configurable OpenAI-compatible generation, validated Together images, draft-first WordPress lifecycle, stable slugs, local SQLite audit/lock, optional social refresh and controlled legacy backup/replace/restore.
- Replaced unsafe raw HTML fragment interface and experimental scripts; updated repository structure, README SVG banner, docs, CI and offline tests.
- Breaking changes: old script commands, raw HTML fragments and direct publish defaults are retired; existing data remains in the original archive. See migration guide.
