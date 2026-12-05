# Security policy

## Immediate action for the original archive

Treat all credentials embedded in the old configuration, prompts and specifications as exposed. Revoke and replace the WordPress application password, Together API key and Facebook token; rotate any other secrets discovered in backups or Git history. Check relevant service access logs. Do not transfer old credential values to this repository. Removing secrets from the new archive does not revoke them or scrub a remote Git repository. If committed, arrange an authorized history cleanup with collaborators and the hosting provider, and review forks, logs, caches and backups.

## Trust boundaries

- Only a trusted local operator configures service URLs, credentials, file locations, job data and publishing permissions. The CLI is not a multi-tenant server or sandbox.
- `.env` is local and ignored by Git; protect it with restrictive permissions or use environment variables from a secret manager. Restrict workspace permissions. Configuration is never injected into the LLM prompt. Do not pass an entire project directory to an untrusted agent.
- Transcripts, generated JSON, provider bodies and images are untrusted. Source identifiers are allowlisted; subprocesses use argument lists, no shell, isolated temp directories and a reduced environment. `yt-dlp` remains a third-party dependency: keep it updated, use trusted installations and isolate it further for hostile inputs.
- Only fixed package assets contain executable JS/CSS. JSON is schema-validated and escaped by Jinja2; browser code uses textContent, not innerHTML, and no generated inline handlers. AI output cannot directly publish HTML. This does not sanitize historic posts; restoration intentionally reintroduces original HTML and must be reviewed.
- HTTP uses verified HTTPS, no redirects, no ambient proxy/netrc, connect/read timeouts and bounded response sizes. Timeouts are not a hard real-time limit. Provider endpoints are trusted configuration; private-network addresses are not blocked, so do not let untrusted users set endpoints. Remote writes are not blindly retried.
- Images are decoded, size-limited, converted to RGB PNG and re-encoded before upload; keep Pillow patched. Remote image reuse checks the current slug and MIME type, not semantic quality.
- Draft creation precedes publication; public writes require `--confirm`. The local SQLite lock serializes mutations that share the same state file; WordPress does not provide an atomic compare-and-swap or universal idempotency key. Other machines, plugins, editors and API timeouts can race. Inspect remote state after ambiguous outcomes, do not blindly retry, and restrict editing during migration.
- WordPress role, theme, editor, sanitization and CSP must be evaluated on a staging site. Do not disable sanitization globally. Inline trusted assets may be stripped; install an independently reviewed WordPress-side integration if necessary.
- Use a dedicated least-privilege account, staging site, restricted keys and provider spending limits. Do not use shared administrator credentials. Check terms, copyright, privacy and data retention before transmitting transcripts to an external model.

## Remaining limits

Structural checks do not prove truth, CEFR alignment or the entailment of a fact/fiction excerpt. A teacher must review. The local source digest detects accidental mismatches, not malicious tampering by a user who controls the workspace. Audit records are local and not tamper-proof. Dependency ranges are not a locked deployment; use a reviewed lockfile and dependency vulnerability audit for production. No live credential, remote site, comprehensive penetration test or supply-chain audit was performed for this delivery. Do not claim that every possible vulnerability has been eliminated.

Report suspected vulnerabilities privately to the repository owner; avoid public issues containing credentials, private transcripts or exploitable details.

## Groq and CI credential guard

For Groq, set `LLM_BASE_URL=https://api.groq.com/openai/v1`, `LLM_API_KEY` and `LLM_MODEL` in your private `.env`. Revoke any previously exposed key at https://console.groq.com/keys. Removing a key from the working tree does not remove it from Git history.

`python scripts/check_secrets.py` in a Git checkout detects tracked private dotenv files and recognizable Groq key patterns without printing matched values. It is not a comprehensive secret scanner and does not audit historical commits. Rotate exposed credentials and audit history separately.
