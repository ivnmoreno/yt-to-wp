<p align="center"><img src="assets/banner.svg" alt="yt-to-wp — Authentic video. Structured lessons. Interactive learning." width="100%"></p>

# YouTube to WordPress

**An AI-assisted English lesson engineering toolkit for teachers and content teams.** Convert authentic video transcripts into validated, interactive CEFR-targeted learning materials, preview them locally, and publish reviewed lessons to WordPress.

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white) ![Release 0.2.2](https://img.shields.io/badge/version-0.2.2-167C80) ![CEFR A1–C2](https://img.shields.io/badge/CEFR-A1%E2%80%93C2-234D63) ![Security](https://img.shields.io/badge/publishing-draft%20first-167C80)

[Quick start](#quick-start) · [Workflow](#workflow) · [Configuration](#configuration) · [Documentation](#documentation) · [Testing](#testing)

> **Migration notice:** This is the modernized 0.2.2 codebase. The previous shell scripts, raw AI HTML workflow and credential-bearing configuration have been replaced. Read [migration notes](docs/migration.md) before connecting a live site. Rotate every previously exposed credential.

## What it creates

| Learning component | Implementation |
|---|---|
| Summary | Introduction, 2–5 sections, conclusion; interactive vocabulary and pronunciation |
| Vocabulary | 15 terms, IPA, definitions, examples and flashcards |
| Discourse and collocations | 8–10 connectors, 8–10 chunks, 5 de-chunking tasks |
| Listening | Guided notes, comprehension questions, observation checklist |
| Assessment | 15 vocabulary gaps, 10 multiple-choice questions, 5 fact/fiction questions with source excerpts |
| Extension | Individual, pair and group activities with difficulty indicators |
| Featured media | Optional Together AI illustration, reusable media or validated local image |

**CEFR alignment is a target, not a certified assessment.** Teachers review the generated lesson for linguistic accuracy, instructional suitability, factual grounding and rights to use the source before publishing.

## Quick start

Python 3.11 or newer. From the repository root on Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[youtube,dev]'
```

Windows PowerShell: use `.venv\Scripts\Activate.ps1` to activate the environment. The `youtube` extra is unnecessary for offline transcripts.

### Try without API keys

```bash
yt-to-wp validate examples/offline-job
yt-to-wp render examples/offline-job
```

Open `examples/offline-job/preview.html` in a browser. This is a synthetic smoke-test lesson, not a certified language lesson or a real YouTube video. It demonstrates the interface without paid services.

### Configuration

```bash
cp .env.example .env
chmod 600 .env
```

Fill in only the settings required for the services you intend to use. `.env` is ignored by Git; do not copy credentials from the compromised original archive. On Windows use filesystem ACLs instead of `chmod`.

| Variable | Purpose |
|---|---|
| `WORDPRESS_URL` | HTTPS REST base, e.g. `https://your-site.example/wp-json/wp/v2` |
| `WORDPRESS_TRUSTED_ORIGIN` | Required approved origin, e.g. `https://your-site.example` (no path) |
| `WORDPRESS_USERNAME`, `WORDPRESS_APP_PASSWORD` | Dedicated WordPress account and application password |
| `WORDPRESS_CATEGORY_IDS` | Optional comma-separated numeric category IDs |
| `WORDPRESS_FALLBACK_MEDIA_ID` | Optional existing image attachment ID; otherwise no fallback |
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | OpenAI-compatible HTTPS endpoint base (including `/v1` where required), key and model |
| `LLM_TRUSTED_ORIGIN` | Required for custom LLM origins; optionally restrict built-in provider origins |
| `TOGETHER_API_KEY`, `TOGETHER_IMAGE_MODEL` | Optional Together image-generation service |
| `FB_ACCESS_TOKEN`, `FB_GRAPH_VERSION` | Optional Facebook scrape credentials and explicitly supported API version |

Process environment takes precedence over `.env`. Use `--env-file PATH` before a subcommand to select a different configuration. Do not send `.env` to a language model. Only trusted operator configuration may specify provider endpoints. The endpoint must match its separately configured HTTPS origin (hostname and port). The built-in LLM origins are `https://api.groq.com`, `https://api.openai.com`, `https://openrouter.ai` and `https://api.together.xyz`; set `LLM_TRUSTED_ORIGIN` explicitly to approve a different origin or pin one built-in provider. This checks configuration consistency, not DNS or protection against a compromised local operator.

## Workflow

```mermaid
flowchart LR
    A[YouTube / local transcript] --> B[Isolated source snapshot]
    B --> C[LLM or external agent]
    C --> D[Versioned lesson JSON]
    D --> E[Schema + consistency checks]
    E --> F[Trusted HTML renderer]
    F --> G[Local preview]
    G --> H[WordPress draft]
    H --> I[Explicit publish]
    I --> J[Optional social refresh]
```

### 1 · Prepare a source

```bash
yt-to-wp prepare 'https://www.youtube.com/watch?v=YOUR_VIDEO_ID' workspace/lesson-01 --level B2
```

Replace `YOUR_VIDEO_ID` with the actual 11-character identifier. Manual English captions are preferred, then native automatic captions, then general English automatic captions. Alternatively:

```bash
yt-to-wp prepare YOUR_VIDEO_ID workspace/lesson-01 --level C1 \
  --transcript transcript.txt --title 'Original video title'
```

### 2 · Generate structured lesson data

```bash
yt-to-wp generate workspace/lesson-01
```

Requires a configured OpenAI-compatible JSON-mode provider. Or use a separate AI assistant without giving it credentials or tools:

```bash
yt-to-wp prompt workspace/lesson-01
```

Give `generation-prompt.txt` to the assistant and save its JSON response as `workspace/lesson-01/lesson.json`. The AI does not execute publishing commands.

### 3 · Validate and preview

```bash
yt-to-wp validate workspace/lesson-01
yt-to-wp render workspace/lesson-01
```

Review `preview.html`, the source snapshot, the answer key and the fact/fiction excerpts. Edit only `lesson.json` and revalidate. The source digest prevents accidentally binding a lesson to a different transcript.

### 4 · Create and review a draft

```bash
yt-to-wp draft workspace/lesson-01
# Optional AI illustration (may incur costs):
# yt-to-wp draft workspace/lesson-01 --generate-image
# Or use an existing local image:
# yt-to-wp draft workspace/lesson-01 --image illustration.png
```

Choose the image option on the **first** draft creation. Drafting a matching existing lesson reuses that post rather than modifying it. Review the WordPress draft in your actual theme. Some WordPress installations strip trusted inline JS/CSS; do not weaken site-wide sanitization to work around this. Use a properly reviewed site integration or publish static content by another method if scripts are unsupported.

### 5 · Explicitly publish

```bash
yt-to-wp publish workspace/lesson-01 --confirm
# Optional, after successful publication:
yt-to-wp social workspace/lesson-01
```

Publication refuses a draft whose raw content or title differs from the validated local lesson and rechecks the remote revision immediately before mutation. WordPress does not provide an atomic compare-and-swap; prevent external edits during publication. The operation may be visible to others. Facebook refresh is best effort; preview timing is not guaranteed.

### Batch and legacy operations

```bash
yt-to-wp batch-prepare queue.txt workspace --level B2
yt-to-wp batch-build workspace  # Generates missing lessons using configured LLM; never publishes
yt-to-wp legacy-list 51 --limit 250
yt-to-wp legacy-prepare 123 workspace/legacy-123 --level B2
```

A queue contains one URL/ID per line; it is never destructively edited. Batch-build validates and renders prepared jobs, generating missing JSON via the configured provider (paid usage may apply). Review each job individually before publishing. See [migration guide](docs/migration.md) for controlled legacy replacement and rollback.

## Project layout

```text
yt-to-wp/
├── .github/                  # CI, security scanning and Dependabot
├── assets/banner.svg          # Repository banner (editable SVG source)
├── docs/                     # Architecture, operations, migration, security
├── examples/offline-job/      # Synthetic, credential-free demonstration
├── scripts/browser_smoke.py   # Optional offline interactive browser test
├── src/yt_to_wp/
│   ├── assets/               # JSON Schema, trusted HTML/CSS/JS
│   ├── cli.py                # Explicit application operations
│   ├── core.py               # Configuration, bounds, local I/O
│   ├── source.py             # Caption ingestion, source snapshots
│   ├── lesson.py             # Data contract and consistency
│   ├── providers.py          # HTTPS, LLM, image and social adapters
│   ├── render.py             # Deterministic escaped rendering
│   ├── wordpress.py          # Draft lifecycle, media and audit lock
│   └── legacy.py             # Backup, migrate and restore
├── tests/                    # Offline unit and integration tests
├── .github/workflows/ci.yml   # CI checks
├── .env.example              # No credentials
├── .gitignore
├── pyproject.toml
├── SECURITY.md
└── README.md
```

## Testing

```bash
python -m pytest -q --cov=yt_to_wp --cov-branch
python scripts/check_secrets.py  # in a Git checkout
ruff check .
python -m build
```

### Security and clean publication

Install security tools in the project environment, and install Gitleaks separately from its official releases:

```bash
python -m pip install -e '.[security,dev,youtube]'
python scripts/check_secrets.py  # stage intended files first
gitleaks git --staged --redact
gitleaks git --log-opts='--all' --redact  # after first commit; scan fetched history
bandit -r src scripts -ll -ii
pip-audit
```

Generate and review a hash-pinned deployment lock for your Python version and platform before installing on a production machine:

```bash
pip-compile --extra youtube --generate-hashes --output-file runtime.lock pyproject.toml
pip-audit --require-hashes -r runtime.lock
# In a fresh virtual environment, install dependencies from the reviewed lock:
python -m pip install --require-hashes -r runtime.lock
python -m pip install --no-deps .
python -m pip check
```

Omit `--extra youtube` if only local transcripts are needed. Do not copy a lock generated on an incompatible interpreter/platform without review. CI resolves and audits a fresh lock; this delivery does not claim that a specific deployment lock was generated or audited. Start from a clean Git history, enable secret scanning/push protection where available, and require successful CI and Security jobs before public release. See [SECURITY.md](SECURITY.md) for credential revocation and release gates.


Optional browser smoke:

```bash
python -m pip install playwright
python -m playwright install chromium
python scripts/browser_smoke.py
```

Use `CHROMIUM_PATH` to select an installed Chromium executable. Live provider and WordPress integration tests are **not** part of the offline suite; perform a staging smoke with newly rotated credentials first.

## Documentation

- [Architecture and data contract](docs/architecture.md)
- [Operating and migration guide](docs/migration.md)
- [Security model and residual risks](SECURITY.md)
- [Delivered changes and verification](docs/verification.md)
- [Changelog](CHANGELOG.md)

The original project archive is not redistributed. Historical content, secrets and deployment-specific data must remain in your private backups. No open-source license has been assigned by this migration; the owner must decide licensing before any public release.
