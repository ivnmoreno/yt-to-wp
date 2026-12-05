# Changelog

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
