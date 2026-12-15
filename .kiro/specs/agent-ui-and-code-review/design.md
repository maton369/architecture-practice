# Design Document

## Overview

Add a reusable Playwright workflow for the 01 rendered UI, update user-level Skills with the authorized workflow and review boundaries, and close the verified comment-documentation gaps in important Go entrypoints. The Playwright execution in this task is a user-approved, one-time host exception; the repository's default browser policy remains unchanged.

## Architecture

The workflow builds the existing Go binary, starts it bound to a loopback address with a newly created temporary `DATA_DIR`, and uses the locally installed Playwright package to launch a fresh browser context. Browser requests are routed only to the exact local app origin. Separate browser contexts represent synthetic users. At teardown, the browser and app are stopped and only the known temporary database directory is removed. Screenshots and a structured JSON summary are retained under a unique ignored `.cache` directory for inspection.

The browser test runs after the app is ready and does not use Compose or its persistent named volume. It exercises rendered forms, checks access-denied outcomes via both visible UI and attempted requests, and records console errors, failed requests, and assertion failures. The existing HTTP tests remain the authoritative lower-level checks.

## Components and Interfaces

- `apps/01-monolith/scripts/playwright_ui.mjs`: owns temporary-directory creation, server lifecycle, Playwright context lifecycle, allowlisted requests, UI assertions, screenshots, result JSON, and explicit failure reporting. It does not modify the existing smoke test.
- Root `.gitignore`: explicitly ignores `.cache/playwright-ui-*/` while keeping the reusable Playwright script and documentation tracked.
- `apps/01-monolith/Makefile`: exposes a documented UI verification target that builds and runs the script using the already installed local Playwright package; it does not add a runtime or application dependency.
- `apps/01-monolith/cmd/library/main.go`: document the verified responsibilities and shutdown/health contracts of `run`, `health`, and `serve`; do not change runtime behavior.
- `~/.agents/skills/playwright-ui-review/SKILL.md`: reusable user-level workflow. It requires following each target repository's policy, explicit approval before a host exception, local-only navigation, disposable test data, and truthful evidence reporting.
- `~/.agents/skills/human-maintainability/SKILL.md`: clarify that configured mechanical rules can check only defined syntax/presence properties and cannot certify comment accuracy, usefulness, or rationale.

The test runner uses Node's built-in APIs and the locally installed `playwright` module. It reports a clear failure if Playwright or its browser executable is unavailable; it does not install dependencies or silently substitute another browser.

## Data Models

No application schema or persisted data model changes.

- Temporary app data: one unique directory passed through `DATA_DIR`, containing only the test SQLite database and any app-created sidecar files.
- Evidence: one unique ignored directory under `.cache`, matching the explicit `.gitignore` pattern `.cache/playwright-ui-*/`, containing named screenshots and a JSON summary with test results, console errors, request failures, and output paths.
- Browser state: a fresh non-persistent Playwright context per synthetic user; cookies and session state do not survive the run.

## Error Handling

- Startup failure, bind conflict, missing Playwright/browser, or failed health readiness causes an explicit non-zero result before UI assertions.
- Failed assertions, console errors, failed local app requests, and unexpected statuses are recorded in the JSON report and cause a non-zero result.
- Teardown runs for both success and failure: close contexts/browser, stop and wait for the app process, then remove only the exact temporary data directory created by this invocation.
- If cleanup fails, report it as a failure and retain the path for manual cleanup rather than claiming success.
- Future use without explicit host approval or a compliant disposable VM is reported as unverified; no integrated browser or weaker environment is substituted.

## Security

- 認可: this task has explicit user approval for a narrowly scoped host Playwright exception. It applies only to this verification run; the repository's default host-browser prohibition remains in force for future runs. The test verifies both the rendered read-only state and server-side rejection for anonymous and read-only users.
- Browser profile: use a new ephemeral Playwright context, not a persistent context or the user's browser profile. Disable downloads and service workers if supported by the installed Playwright version.
- Network: use Playwright request routing to allow only the exact loopback origin of the temporary test app and abort all other page requests. The app binds to loopback only. No external URL is opened.
- Test data: never use the Compose named volume or a pre-existing learner directory. The server receives only the invocation-owned temporary data path.
- Evidence: store screenshots and report under a unique `.cache/playwright-ui-*` directory explicitly ignored by the root `.gitignore`; keep source scripts tracked and do not capture unrelated host windows or include credentials.
- Authorization checks: verify that anonymous and read-only users cannot mutate data through server responses and that the temporary database remains unchanged; hidden controls alone do not satisfy the check.
- 返す項目: the local rendered pages and the structured test result only; do not include credentials, user profile data, or unrelated host content.
- 取得量の上限: use the existing bounded catalogue (100 books) and retain only the screenshots and JSON evidence produced by this run.
- This host exception is not represented as a disposable VM or as a change to the shared repository browser policy.

## Invariants and Impact

- No application behavior, schema, production dependencies, Compose lifecycle, persistent learner data, or other products change.
- CRUD, borrow, and return remain governed by existing domain/service authorization and storage invariants.
- The UI workflow operates only against its invocation-owned local app and temporary database; the existing `make smoke` behavior is preserved.
- `cmd/library/main.go` comments describe only behavior verified from its code and tests. Do not add comments that merely repeat statements or infer undocumented intent.
- User-level Skill edits apply across workspaces and therefore must describe generic safeguards; repository-specific permission is still evaluated for each run.
- No new technical runtime is selected; the implementation reuses locally installed Playwright and existing Go/Node runtimes.
- Alternative: use the VS Code-integrated browser. Rejected because the requested workflow is specifically local Playwright and the user authorized a narrow local run; future use still follows the repository policy.

## Testing Strategy

- Map Requirements 1–4 to a Playwright run that selects Alice, Bob, viewer, and anonymous contexts; exercises rendered catalogue/detail/create/update/delete and borrow/return flows; and confirms denied mutations and cross-user loan access.
- Use only temporary `DATA_DIR`; assert seeded state is present at startup, verify successful CRUD/loan state transitions, and confirm denied mutations do not alter relevant state.
- Capture and inspect screenshots and structured JSON results. Ensure console errors, failed local requests, missing browser dependencies, and assertion failures cause a non-zero result.
- Run existing `make -C apps/01-monolith check` and HTTP smoke only where safe; the Playwright test is independent of persistent Compose data.
- Review comments against the human-maintainability contract and add only verified, useful comments to important entrypoints. Run Go formatting, lint, and tests to ensure no behavior change.
- Run the repository plan/spec check, Python lint/format/tests, and documentation-reference checks. Report human Q01/Q09 evidence as unverified until the learner completes those activities.
