# Design Document

## Overview

Add language-specific documentation-comment rules, make them a Tier 1 condition, and introduce a PR CI workflow for this repository. Python docstrings follow the current Google Python Style Guide; Go comments follow Google Go guidance and the Go doc-comment convention. Japanese explanatory text remains the repository default.

The workflow will run repository plan/Python checks and the existing 01 `make check`. A PR-only placeholder job will visibly do nothing after CI succeeds; it is not a deployment. No AWS resources, credentials, deployment services, or application dependencies are added.

The current working tree contains unrelated pending work. The project PR will be developed in a clean worktree based on `origin/main`, and will contain only this specification and the approved docstring/Tier 1/CI changes. Existing edits in the current repository and shared `claude-skills` repository remain untouched except for the requested additions to the relevant skill files.

## Architecture

```mermaid
flowchart LR
    PR[Pull request] --> CI[GitHub Actions CI]
    PUSH[Push to main] --> CI
    CI --> ROOT[Plan and Python checks]
    CI --> APP[01 monolith make check]
    ROOT --> STATUS[Required workflow result]
    APP --> STATUS
    STATUS -->|PR checks succeeded| PLACEHOLDER[No-op placeholder]
    PLACEHOLDER --> NOTE[No deployment performed]
```

The workflow uses `pull_request` and `push` to `main`; it does not use `pull_request_target`, path filters, or privileged deployment triggers. The validation job checks the current repository contracts and the existing implemented app. The placeholder job is conditioned on a successful PR validation and runs no checkout, credential, network, or mutation step. Pushes to `main` run validation but do not run the placeholder.

The code comment rules have two language-specific forms:

- Python: module docstrings are the first statement before imports. Public modules, classes, functions, and methods use triple-double-quoted Google-style docstrings. Include `Args`, `Returns`, `Yields`, and `Raises` only when applicable; type annotations remain the source of type information.
- Go: every maintained named type, function, and method declaration in the 01 monolith has a Go doc comment beginning with its identifier, including unexported declarations and tests. Do not copy Python section headings into Go. Comment accuracy and usefulness remain subject to human review.

## Components and Interfaces

| Component | Responsibility |
|---|---|
| `docs/CODING_STANDARDS.md` | Normative language-specific doc-comment rules, checked sources, Tier 1 enforcement, and semantic-review limits |
| Root `AGENTS.md`, `apps/01-monolith/AGENTS.md`, and `apps/01-monolith/CLAUDE.md` | Short rules and links to the common standard; avoid duplicating a long reference |
| Shared `readable-code` and `human-maintainability` Skills | Reusable writing and review rules. Extend existing local edits without discarding them; the shared Skills repository is local-only in this task |
| `docs/QUALITY_TIER1.md` | Add Q10 and require its evidence before an app is described as Tier 1 complete |
| `ruff.toml` | Set pydocstyle convention to Google and enable rules for public Python documentation |
| `apps/01-monolith/.golangci.yml` | Enable the `revive` exported-comment rule for Go public API documentation |
| `apps/01-monolith/scripts/check_go_doc_comments.go` | Use the Go standard-library parser and AST to check every maintained named Go type/function/method declaration, including tests, for a doc comment beginning with the declaration identifier |
| `apps/01-monolith/scripts/check_go_doc_comments_test.go` | Verify checker acceptance and rejection cases without adding dependencies |
| `apps/01-monolith/Makefile` | Run the Go documentation checker from the existing `check` target |
| `apps/01-monolith/internal/web/books.go` | Add only justified Go comments to the attached handlers where the HTTP/domain boundary or a non-obvious contract benefits from documentation |
| `scripts/check_tier.py` and `apps/01-monolith/scripts/check_quality_tier.py` | Keep the 01 Tier 1 supplemental check self-contained for GitHub-hosted runners by checking in the current checker snapshot and resolving it before user-local Skills |
| `.github/workflows/ci.yml` | Run root checks and 01 `make check` on pull requests and pushes to `main`; provide an isolated no-op PR placeholder |
| `docs/adr/0006-github-actions-ci.md` | Record why GitHub Actions is used for this requested PR verification and why deployment is deliberately absent |
| PR description / final response | Provide the reusable GPT investigation prompt without requiring an extra documentation file |

The CI job uses pinned official checkout/setup actions, explicit Go/Python/Node versions, a bounded timeout, concurrency cancellation, read-only `GITHUB_TOKEN` permissions, and `persist-credentials: false`. Tool versions used by checks are pinned. The exact action SHAs and release assets are verified at implementation time. The 01 app checker runs the repository-local quality-tier checker snapshot, so CI does not need access to the private shared-Skills repository or a secret.

The Go doc-comment checker runs from the 01 monolith root, parses maintained `.go` files with `go/parser`, and inspects `ast.FuncDecl` and `ast.TypeSpec` declarations. For each declaration it requires an attached Go documentation comment group whose first word is the declared identifier; standalone type declarations may use the comment attached to their enclosing `GenDecl`. It checks production and test files, including unexported declarations. It skips vendored and generated Go source, build/cache/VCS directories, and does not treat anonymous function literals as declarations. Parse errors and policy violations are reported with file and line and fail the command. The checker itself is subject to the same rule.

## Data Models

No application schema, fixture, or persisted learner data changes.

The workflow has no deployment environment or deployment secret. Its only output is GitHub Actions status. The placeholder job produces a log line explicitly stating that deployment is not configured and no deployment occurred.
The copied Tier 1 checker is development-only source and is not included in the application runtime image or dependency graph.

Q10 records four evidence types:

1. Python lint detects missing public module/class/function/method docstrings and Google-style structural violations.
2. Go lint detects missing or malformed Go doc comments for exported declarations.
3. The repository-local Go AST checker detects missing comments and identifier-prefix violations for every maintained named type, function, and method declaration, including private declarations and test code.
4. Human review checks that Japanese descriptions are accurate, meaningful, and not redundant. Passing lint and AST checks alone does not satisfy this semantic review.

## Error Handling

- Any root check, setup, lint, test, or app check failure fails the validation job and prevents the placeholder job from running.
- A Go parse error, missing declaration comment, or incorrect comment prefix fails the local checker with a source location and therefore fails `make check` and CI.
- A failed action download or checksum verification fails CI; the workflow does not continue with an unverified tool.
- The Tier 1 checker path resolves to the checked-in snapshot before checking user-local Skills; an unavailable checker remains an explicit failure.
- The placeholder job never reports a deployment success. Its output states that no deployment occurred.
- A queued, cancelled, or failed GitHub Actions run is reported as such; only a completed green workflow counts as verified CI.
- Missing GitHub Actions permission, external service limitation, or unavailable runner is recorded as unverified, not as success.

## Security

- 認可: アプリケーション利用者の認可は対象外（理由: アプリケーション機能や利用者データを扱わないCI設定の変更）。GitHub Actionsの権限はworkflow単位で制限し、CI jobはrepository contents readのみ、no-op jobはtoken権限なしとする。Repository secrets、AWS credentials、OIDC、environments、`pull_request_target`、`workflow_run`、self-hosted runners、deploy credentialsを使わない。
- 返す項目: workflow logs contain test output and paths only; do not print secrets or user data.
- 取得量の上限: CI runs use a bounded job timeout and only the checks necessary for root plan/Python validation and the 01 monolith.
- Actions run on GitHub-hosted runners. Checkout does not persist credentials. Action references use verified immutable commit SHAs.
- CI does not clone or authenticate to the private shared-Skills repository; the checker snapshot records its source commit for later synchronization.
- No AWS API, infrastructure plan/apply, external application API, or production data is accessed.
- The no-op placeholder has no checkout and no network/mutation command, and is restricted to successful pull request validation.

## Invariants and Impact

- Q10 is a Tier 1 documentation condition; this does not make GitHub Actions or deployment a Tier 1 requirement. Keep the existing statement that CI/CD is not inherently required for Tier 1.
- Python module docstrings appear before imports as required by Python semantics and the selected Google convention. The existing Go file-overview position after imports remains valid.
- Go does not use Python's `Args`/`Returns` structure. Every maintained named type/function/method declaration uses a Go doc comment starting with its identifier; comments explain the declaration in Japanese. The static check enforces presence and prefix, while a human reviews meaning and accuracy.
- The Go checker adds no dependency, changes no application runtime behavior, and scans tests as well as production files. Vendored/generated files and anonymous function literals are excluded because they are not maintained named declarations.
- Existing runtime behavior, application dependencies, Terraform, AWS state, learner data, and other planned apps remain unchanged.
- The Tier 1 checker is copied from `maton369/claude-skills` at commit `6309fe3a984f7dee46fb8ba7604e67a80875521a`; updating it is an explicit repository change, not a workflow-time download.
- The clean PR worktree prevents earlier uncommitted curriculum/app changes from entering this PR. Existing changes in the original worktree and shared Skills repository must not be reset, stashed, or staged as part of this PR.
- ADR: [0006-github-actions-ci.md](../../../docs/adr/0006-github-actions-ci.md) records the user-approved workflow choice. GitHub Actions is used because the requested validation must run on the actual PR; a local-only check cannot prove the hosted workflow runs. A deploy provider is excluded because deployment is explicitly not authorized and this project does not use AWS.
- Sources: [Google Python Style Guide, §3.8](https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings), [Google Go Style Guide](https://google.github.io/styleguide/go/guide.html), [Go doc comments](https://go.dev/doc/comment), [GitHub Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use), and the user-provided Qiita article (flcn-x, 2021-01-30). The Qiita article is an older Python-specific summary; official current guidance takes precedence. Its general Google section layout is used only for Python. Its language preference is not adopted because it conflicts with the user's established Japanese-comment rule.

## Testing Strategy

- Add the linter configuration and run the relevant checks in their current form first to establish failures; add or improve comments only after identifying actual Q10 gaps.
- Python: run `ruff check` and `ruff format --check`; verify the Google docstring convention is active, public API checks are on, and test-only exceptions (if any) are narrow and justified.
- Go: test the checker with fixtures covering named types, standalone and grouped type declarations, functions, methods, tests, missing comments, wrong prefixes, anonymous functions, and parser errors. Run it against the repository and add meaningful comments to every reported maintained declaration. Then run `make -C apps/01-monolith check`; `revive` continues to enforce exported-comment conventions.
- Verify the app Tier 1 check uses `scripts/check_tier.py` with user-local Skills unavailable, then run `make -C apps/01-monolith check`.
- Documentation: run the plan checks, root Python tests, Markdown link/format checks, and Kiro spec checker.
- Workflow: run `actionlint` against `.github/workflows/ci.yml`, inspect action SHAs and permissions, then open a PR and verify the actual GitHub Actions run. The PR's green status is the evidence for the hosted workflow.
- Do not run deployment, AWS, or infrastructure commands. Report those as intentionally out of scope, not as passed.
- Human review is required for comment accuracy and rationale. Automated lint cannot prove understanding or the quality of private-function comments.
