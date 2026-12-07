# Operations and migration

## Move from the original project

1. Keep the original ZIP and working directory in restricted storage. Rotate all embedded credentials and review Git history. Do not merge the old tree into this clean tree indiscriminately.
2. Extract the new archive into a new directory. Set up a virtual environment and copy `.env.example` to `.env` with restrictive permissions. Supply newly rotated credentials and your own WordPress URL, categories, and fallback image ID. No real secrets are included in this delivery.
3. Keep `history.log`, `image_history.log`, `legacy_update_registry.json`, and old backups as a separate read-only historical archive. They are not imported into the new SQLite audit records and are not deleted. Legacy media can be reused manually via configured fallback or supplied image; old media ID history is not automatically trusted.
4. Copy only the URL queue if needed, e.g. `cp /path/to/old/data/to_process.md queue.txt`. Use `batch-prepare` to produce per-video jobs, without changing the queue. Do not copy the old `.env`, config JSON, prompts, executable scripts, bundled yt-dlp binary or secret-bearing historical specs into the new repository.
5. Test the synthetic offline example, then a single real video on a staging WordPress site. Review the preview and draft in the actual theme; verify all interactions, media, credentials, categories and remote IDs. Only then enable public publishing.

## Command mapping

| Previous workflow | Replacement |
|---|---|
| `process_video_optimized.py`, `extract_video_id.py`, `clean_transcript.py` | `yt-to-wp prepare` |
| `SKILL.md`, `GEMINI.md` / hardcoded generation scripts | `yt-to-wp generate` or `yt-to-wp prompt` |
| `assemble_html.py` | `yt-to-wp validate`, `yt-to-wp render` |
| `generate_featured_image.py`, `publish_post.py` | `yt-to-wp draft [--generate-image / --image]`, then `publish --confirm` |
| `trigger_fb_scrape.py` | `yt-to-wp social` |
| `batch_processor.py`, `url_queue_manager.py` | `yt-to-wp batch-prepare`, `batch-build` and per-job review |
| `main.py`, `update_legacy.py`, `scrape_summary.py` | `legacy-list`, `legacy-prepare`, `legacy-replace`, `legacy-restore` |

The old positional script interfaces, raw fragment formats and experimental repair utilities are intentionally not maintained. Existing WordPress posts are not modified automatically. The new implementation has no dummy generation fallback. The prior 15 tests are superseded by tests for the new contracts; they are not claimed to have been rerun unchanged.

## Legacy migration

```bash
yt-to-wp legacy-prepare 123 workspace/legacy-123 --level B2
# Optional --transcript FILE (or --use-summary if the old summary is usable)
yt-to-wp generate workspace/legacy-123
yt-to-wp validate workspace/legacy-123
yt-to-wp render workspace/legacy-123
# Review the preview and backup first. This modifies the existing post:
yt-to-wp legacy-replace workspace/legacy-123 --confirm
# If needed, after reviewing the raw original HTML (may contain unsafe old scripts):
yt-to-wp legacy-inspect workspace/legacy-123
# Review the original HTML manually; inspection is only advisory.
yt-to-wp legacy-restore workspace/legacy-123 --confirm --acknowledge-original-html
```

The legacy command takes a raw editable HTML snapshot and hash before any mutation. It extracts the source YouTube ID from a supported link or iframe. A supplied transcript or a fresh YouTube transcript is preferred. `--use-summary` accepts a legacy summary of at least 50 words as weaker source provenance. The generated lesson will be grounded in that summary, not verified against the actual video. A legacy replacement preserves the existing post title/status rather than renaming it; verify that its CEFR label agrees with the selected level before continuing. Restore refuses to overwrite a subsequent content edit. Keep the job directory and a separate site backup; remote replacement is not transactional across external editors.

## Recovery

- Missing captions: supply a legally obtained transcript and title; no automatic audio transcription.
- Model output rejected: inspect the schema, edit the JSON or preserve the previous file and regenerate. A model must support JSON object response mode for `generate`.
- Provider errors: CLI returns 1 (argparse usage errors return 2). Bodies and secrets are deliberately not printed. Check service dashboards for details. For uncertain writes, inspect WordPress first. A slug collision or content mismatch requires manual reconciliation; do not delete remote posts blindly.
- Draft already exists: exact raw content matches return the existing post. Different content is refused. Review and reconcile the existing draft via WordPress before rerunning. The CLI never silently overwrites it.
- Image generation error: check Together usage and WordPress media; rerun the draft without generation to use configured fallback or no image. Existing image reuse is per source video.
- Audit database: `~/.yt-to-wp/state.sqlite3` by default. Share this path across all local jobs. `--state PATH` can set another trusted path. Query the `audit` table locally; the database records operation types and outcomes, not passwords or provider bodies. Preserve job receipts separately.
- WordPress strips JS/CSS: stop and test an approved WordPress integration. Do not grant broader capabilities or disable global sanitization merely to make the application work.
- If a public post has been changed externally, the application's compare-before-write guard should refuse divergent raw content, but it cannot prevent a simultaneous remote edit.

## Upgrade from 0.2.1 to 0.2.2

- In your private `.env`, add `WORDPRESS_TRUSTED_ORIGIN` (HTTPS scheme, hostname and optional port, no REST path). For a custom LLM endpoint, add `LLM_TRUSTED_ORIGIN`; it can also pin a supported built-in provider. See README configuration. Review these independently rather than accepting an unexpected endpoint.
- Recreate or upgrade the virtual environment using the new dependency requirements. Generate and audit a platform-specific deployment lock before using production credentials.
- Legacy restore now always requires `--acknowledge-original-html` in addition to `--confirm`. The offline `legacy-inspect` command flags potential active markup without making network calls; it is not a sanitizer.
- Fresh publication: do not copy the former `.git` directory, old secrets, private jobs or generated caches into the new checkout. Run all release checks and publish privately first.
