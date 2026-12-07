# Security policy

## Immediate action for the original archive

Treat all credentials embedded in the old configuration, prompts and specifications as exposed. Revoke and replace the WordPress application password, Together API key and Facebook token; revoke the historically exposed Groq key and unused Google OAuth desktop client, and rotate any other secrets discovered in backups or Git history. Check relevant service access logs. Do not transfer old credential values to this repository. Removing secrets from the new archive does not revoke them or scrub a remote Git repository. If committed, arrange an authorized history cleanup with collaborators and the hosting provider, and review forks, logs, caches and backups.

## Trust boundaries

- Only a trusted local operator configures service URLs, credentials, file locations, job data and publishing permissions. The CLI is not a multi-tenant server or sandbox.
- `.env` is local and ignored by Git; protect it with restrictive permissions or use environment variables from a secret manager. Restrict workspace permissions. Configuration is never injected into the LLM prompt. Do not pass an entire project directory to an untrusted agent.
- Transcripts, generated JSON, provider bodies and images are untrusted. Source identifiers are allowlisted; subprocesses use argument lists, no shell, isolated temp directories and a reduced environment. `yt-dlp` remains a third-party dependency: keep it updated, use trusted installations and isolate it further for hostile inputs.
- Only fixed package assets contain executable JS/CSS. JSON is schema-validated and escaped by Jinja2; browser code uses textContent, not innerHTML, and no generated inline handlers. AI output cannot directly publish HTML. This does not sanitize historic posts; use offline `legacy-inspect`, manually review raw HTML, and explicitly acknowledge original HTML risk in addition to confirming the restore. No inspection result proves the original HTML is safe.
- HTTP uses verified HTTPS, no redirects, no ambient proxy/netrc, connect/read timeouts and bounded response sizes. Timeouts are not a hard real-time limit. WordPress requires `WORDPRESS_TRUSTED_ORIGIN`; the LLM requires an approved built-in origin or explicit `LLM_TRUSTED_ORIGIN`. Matching exact host/port reduces accidental credential forwarding. DNS is not pinned and explicitly trusted private-network addresses are not blocked; do not let untrusted users set configuration. Remote writes are not blindly retried.
- Images are decoded, size-limited, converted to RGB PNG and re-encoded before upload; keep Pillow patched. Remote image reuse checks the current slug and MIME type, not semantic quality.
- Draft creation precedes publication; public writes require `--confirm`. The local SQLite lock serializes mutations that share the same state file; WordPress does not provide an atomic compare-and-swap or universal idempotency key. A second editable-post read checks for changes immediately before mutation, and the response identity/content/status are verified as applicable. Other machines, plugins, editors and API timeouts can still race. Inspect remote state after ambiguous outcomes, do not blindly retry, and restrict editing during migration.
- WordPress role, theme, editor, sanitization and CSP must be evaluated on a staging site. Do not disable sanitization globally. Inline trusted assets may be stripped; install an independently reviewed WordPress-side integration if necessary.
- Use a dedicated least-privilege account, staging site, restricted keys and provider spending limits. Do not use shared administrator credentials. Check terms, copyright, privacy and data retention before transmitting transcripts to an external model.

## Remaining limits

Structural checks do not prove truth, CEFR alignment or the entailment of a fact/fiction excerpt. A teacher must review. The local source digest detects accidental mismatches, not malicious tampering by a user who controls the workspace. Audit records are local and not tamper-proof. Dependency ranges are not a locked deployment; generate a reviewed hash-pinned lock for the deployment interpreter/platform and audit it before production. No live credential, remote site, comprehensive penetration test or supply-chain audit was performed for this delivery. Do not claim that every possible vulnerability has been eliminated.

Report suspected vulnerabilities privately to the repository owner; avoid public issues containing credentials, private transcripts or exploitable details.

## Credential guard and historical exposure

For Groq, set `LLM_BASE_URL=https://api.groq.com/openai/v1`, `LLM_API_KEY` and `LLM_MODEL` in your private `.env`. Revoke any previously exposed key at https://console.groq.com/keys. Removing a key from the working tree does not remove it from Git history.

`python scripts/check_secrets.py` checks the Git index for private dotenv files, common OAuth/token/private filenames, recognized Groq/Google/GitHub key patterns, private-key headers, selected named credential assignments and JSON token values (including recognizable patterns in binary blobs), without printing matched values. Stage changes before running the scanner locally. CI runs this guard on the checked-out commit and a separate pinned Gitleaks image on fetched history and checked-out files. The Python guard alone is not a comprehensive scanner and does not audit historical commits. Rotate exposed credentials and audit history separately.

The historical Google OAuth desktop client credential is not required by the current application. In Google Auth Platform, delete the unused client or replace it if another application needs it. Review and revoke any exposed access/refresh tokens or obsolete grants separately. Keep OAuth JSON and token caches outside the repository. See https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository for coordinated history cleanup; rewriting history does not revoke credentials.

## v0.2.2 release controls

- Dependency floors: Pillow 13.0.0 (including fixes documented at https://pillow.readthedocs.io/en/stable/releasenotes/13.0.0.html), Requests 2.34.2, python-dotenv 1.2.4, and optional yt-dlp 2026.12.6. A permitted version is not a guarantee of security. Keep dependencies updated and audit the resolved graph.
- Caption subprocess output is capped at read time, workspace entries/files/aggregate size are monitored, and POSIX applies `RLIMIT_FSIZE` to individual files. Plugins and user configuration are disabled. Windows and aggregate storage limits are polling-based, not a hard disk quota; child CPU/memory and network traffic are not fully sandboxed.
- CI uses read-only repository permissions, checkout without persistent credentials, SHA-pinned actions, a digest-pinned Gitleaks image, Python 3.11–3.13 tests and wheel smoke, Bandit (medium/high severity and confidence), pip-audit and Dependabot. Review every update and require the checks in GitHub settings.
- The archive excludes `.git`, private credentials and workspace data. This does not revoke keys, delete public forks or verify historical cleanup. Do not restore the former Git history to the new repository.
- Release gate: a clean install of the declared dependency versions, external scanner runs, CI and a staging smoke are required before public release. See `docs/verification.md` for checks actually executed.
