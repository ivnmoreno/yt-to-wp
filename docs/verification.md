# Delivery verification

Executed locally in the supplied environment against the modernized source tree, with Python 3.13.5. No live service requests, credentials, or publication operations were performed.

| Check | Result |
|---|---|
| Pytest offline suite | 74 passed |
| Combined line/branch-aware coverage (coverage.py total) | 76% |
| Python compilation | Passed |
| JavaScript syntax check (Node) | Passed |
| Chromium interactive smoke | Passed: flashcard next/flip/shuffle, vocabulary tooltip, all four exercise groups show/check/reset; no page errors |
| Wheel build | Passed with installed setuptools, no build isolation or dependency download |
| Installed wheel CLI | Version, validation and rendering passed from outside repository, using preinstalled dependencies via PYTHONPATH |
| Original configured secret values | No matches for the three exact original secrets in the delivery scan |

Tests intercept HTTP and mock providers. Chromium loads generated HTML in memory with network requests blocked. An initial direct file navigation was blocked by the local browser policy; the in-memory smoke succeeded. The first isolated wheel invocation lacked dependencies because the environment's installed third-party libraries were not inherited by the new venv; rerunning with the preinstalled dependency path succeeded. A completely clean dependency installation, lint via Ruff, dependency CVE audit, GitHub Actions execution, Python 3.11/3.12 testing, live API contracts and deployment-specific WordPress rendering were not independently verified. CI is configured for three Python versions; it has not been run on GitHub.

The 76% coverage figure is combined statement/branch coverage, not 76% branch-only coverage. No claim is made of exhaustive security or pedagogical validation. The original source archive is unchanged. Read `SECURITY.md` and `migration.md` before deploying.

## 0.2.1 corrective verification

- 43 semicolon statement separators removed across source and tests; Python AST equivalence checked before removing the unused legacy import.
- 75 tests passed under Python 3.13.5, with 76% combined statement/branch coverage.
- Python compilation, targeted AST/token checks for the identified lint issues, CLI version, offline lesson validation and rendering passed.
- The new tracked-file secret guard passed on a fresh Git index; its regression test verified that synthetic Groq credentials and private dotenv files cause failure without printing key values.
- Ruff could not be installed or executed in the available environment. No claim is made that the Ruff gate has passed. CI now runs `ruff check .` with the original lint configuration unchanged.
- Neither input archive contains `src/main.py` or a recognizable Groq key. The separately reported GitHub repository was not supplied or inspected. Credential revocation and remediation of Git history must be performed by the account/repository owner.
