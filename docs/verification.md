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

## 0.2.2 security hardening verification

Source: uploaded `yt-to-wp(1).zip` (37 regular files, no Git history). The replacement archive includes the complete source tree, three new GitHub configuration files and additional security regression tests. The original archive was not modified. No service credentials or live network calls were used by the tests.

| Check | Actual result |
|---|---|
| Offline tests, Python 3.13.5 | **109 passed** (77 baseline cases plus 32 additional cases) |
| Combined statement/branch coverage | 79% (not branch-only coverage) |
| Six previously missed synthetic credential scenarios | All detected without printing matched values |
| Credential guard on the complete, freshly staged release tree | Passed |
| Git staged diff whitespace checks | Passed |
| Python compilation and JavaScript syntax check | Passed |
| GitHub workflow and Dependabot YAML parsing | Passed; this is not workflow execution |
| Wheel build | Passed with installed setuptools 82.0.1, no network or build isolation |
| Wheel installation and CLI smoke from outside the source checkout | Version 0.2.2, offline validate and render passed with preinstalled dependencies |
| Fresh resolution of declared dependency floors | **Not verified**; package index unavailable in the inspection environment |
| External Gitleaks, Bandit, pip-audit and Ruff | **Not executed**; tools unavailable locally |
| Hash-pinned deployment lock | **Not generated or audited locally**; documented procedure and CI resolution/audit provided |
| Python 3.11/3.12 and GitHub Actions | **Not executed**; CI configured |
| Live WordPress, provider and yt-dlp integrations | **Not executed**; staging verification required |

The offline environment used Pillow 12.3.0, Requests 2.32.5 and python-dotenv 1.2.2. These are below the new dependency floors: the successful offline tests and wheel build are not evidence of compatibility with the newly declared versions or of a vulnerability-free installation. Never deploy that older environment. Install and test the declared requirements in a fresh virtual environment. The earlier full suite initially caught a missed single-quoted secret assignment in the expanded scanner; the regex was corrected and the final full suite passed.

### Disposition of the preceding security audit

| Finding | v0.2.2 disposition |
|---|---|
| SEC-001 | Dependency requirement excludes Pillow releases below 13.0.0; fresh installation/audit pending. |
| SEC-002 | Expanded Git-index scanner and six-case regression; external Gitleaks configured, execution pending. |
| SEC-003 | Restored CI and added security workflow; remote execution pending. |
| SEC-004 | Expanded private filename exclusions and scanner checks. |
| SEC-005 | Raised selected dependency floors, bounded optional yt-dlp, provided lock generation and audit; complete lock/audit pending. |
| SEC-006 | Exact approved HTTPS origin guard; trusted local configuration and DNS remain outside the protection boundary. |
| SEC-007 | Added fresh revision check and mutation response checks; unavoidable remote race remains. |
| SEC-008 | Offline inspection and separate explicit raw-HTML acknowledgment; not sanitization. |
| SEC-009 | Non-finite, duplicate and excessive-depth JSON checks applied to local and provider inputs. |
| SEC-010 | Bounded stdout read, workspace monitoring and POSIX per-file kernel limit; not a hard aggregate resource quota or sandbox. |

The result is a hardened **release candidate**, not final security acceptance. Credential revocation, GitHub configuration, reviewed deployment lock, external security scans, clean installation with declared dependencies, CI and staging verification remain necessary before public release.
