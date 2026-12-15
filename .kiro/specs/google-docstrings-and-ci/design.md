# Design Document

## Overview

Add language-specific documentation-comment rules, make them a Tier 1 condition, and introduce a PR CI workflow for this repository. Python docstrings follow the current Google Python Style Guide; Go comments follow Google Go guidance and the Go doc-comment convention. Japanese explanatory text remains the repository default.

The workflow will run repository plan/Python checks and the existing 01 `make check`. A PR-only placeholder job will visibly do nothing after CI succeeds; it is not a deployment. No AWS resources, credentials, deployment services, or application dependencies are added.

The current working tree contains unrelated pending work. Preserve every pre-existing change and make this task's edits in place without staging unrelated files. The attached `apps/01-monolith/cmd/library/main.go` already contains useful Japanese comments for its entry point, modes, health check, and server shutdown; retain them and add only missing or inaccurate documentation.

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

The current source-comment rules have two language-specific forms:

- Python: module docstrings are the first statement before imports. Every maintained module, named class, function, and method in implementation and test files uses a triple-double-quoted Google-style docstring. Include `Args`, `Returns`, `Yields`, and `Raises` only when they add information beyond annotations and behavior.
- Go: every maintained named type, function, and method in implementation and test files uses a Go doc comment beginning with its identifier. Do not copy Python section headings into Go.
- Other implementation languages added later: document each named declaration using that language's idiomatic form; define the exact syntax, coverage, generated/dependency exclusions, and static-check capability in the shared standard before or with its first implementation.

Explanatory text is Japanese by default. Comments must explain responsibility, behavior, contract, rationale, or the test scenario, not merely restate code. Anonymous function literals are not separate declarations. Exclude generated and third-party/vendor code and repository build/cache/VCS directories. Static checks verify syntax/presence and the enforceable language conventions; people review accuracy and usefulness.

## Components and Interfaces

| Component | Responsibility |
|---|---|
| `docs/CODING_STANDARDS.md` | Normative language-specific doc-comment rules, checked sources, Tier 1 enforcement, and semantic-review limits |
| Root `AGENTS.md`, `apps/01-monolith/AGENTS.md`, and `apps/01-monolith/CLAUDE.md` | Short rules and links to the common standard; avoid duplicating a long reference |
| Shared `readable-code` and `human-maintainability` Skills | Reusable writing and review rules. Extend existing local edits without discarding them; the shared Skills repository is local-only in this task |
| `docs/QUALITY_TIER1.md` | Add Q10 and require its evidence before an app is described as Tier 1 complete |
| `ruff.toml` | Set pydocstyle convention to Google and enable rules for public Python documentation |
| `scripts/check_python_docstrings.py` | Use Python `ast` to require docstrings on every maintained module, named class, function, and method, including private declarations and tests; report file and line |
| `scripts/test_python_docstrings.py` | Test presence enforcement, nested declarations, generated/dependency exclusions, and syntax errors |
| `apps/01-monolith/scripts/check_go_doc_comments.go` | Use Go's standard parser and AST to require comments on all maintained named types/functions/methods, including private declarations and tests; report file and line |
| `apps/01-monolith/scripts/check_go_doc_comments_test.go` | Test declarations, comment prefixes, grouped types, tests, exclusions, and parser errors |
| `apps/01-monolith/Makefile` | Run both repository-wide Python docstring and Go doc-comment checks from `check` |
| `.github/workflows/ci.yml` | Run root checks and 01 `make check` on pull requests and pushes to `main`; provide an isolated no-op PR placeholder |
| `docs/adr/0006-github-actions-ci.md` | Record why GitHub Actions is used for this requested PR verification and why deployment is deliberately absent |
| PR description / final response | Provide the reusable GPT investigation prompt without requiring an extra documentation file |

The CI job uses pinned official checkout/setup actions, explicit Go/Python/Node versions, a bounded timeout, concurrency cancellation, read-only `GITHUB_TOKEN` permissions, and `persist-credentials: false`. Tool versions used by checks are pinned. The exact action SHAs and release assets are verified at implementation time.

## Data Models

No application schema, fixture, or persisted learner data changes.

The workflow has no deployment environment or deployment secret. Its only output is GitHub Actions status. The placeholder job produces a log line explicitly stating that deployment is not configured and no deployment occurred.

Q10 records three evidence types:

1. Ruff applies the configured Google convention to supported Python docstring rules; the repository-local Python AST checker detects missing docstrings for every maintained module, named class, function, and method, including private declarations and tests.
2. The repository-local Go AST checker detects missing comments and identifier-prefix violations for every maintained named type, function, and method, including private declarations and tests.
3. Human review checks Japanese wording, accuracy, rationale, test intent, and absence of redundant commentary. Passing automated checks does not satisfy this semantic review.

## Error Handling

- Any root check, setup, lint, test, or app check failure fails the validation job and prevents the placeholder job from running.
- A Python parse error, missing docstring, Go parse error, missing comment, or incorrect Go identifier prefix fails the relevant checker with a source location and therefore fails `make check`.
- A failed action download or checksum verification fails CI; the workflow does not continue with an unverified tool.
- The placeholder job never reports a deployment success. Its output states that no deployment occurred.
- A queued, cancelled, or failed GitHub Actions run is reported as such; only a completed green workflow counts as verified CI.
- Missing GitHub Actions permission, external service limitation, or unavailable runner is recorded as unverified, not as success.

## Security

- 認可: アプリケーション利用者の認可は対象外（理由: アプリケーション機能や利用者データを扱わないCI設定の変更）。GitHub Actionsの権限はworkflow単位で制限し、CI jobはrepository contents readのみ、no-op jobはtoken権限なしとする。Repository secrets、AWS credentials、OIDC、environments、`pull_request_target`、`workflow_run`、self-hosted runners、deploy credentialsを使わない。
- 返す項目: workflow logs contain test output and paths only; do not print secrets or user data.
- 取得量の上限: CI runs use a bounded job timeout and only the checks necessary for root plan/Python validation and the 01 monolith.
- Actions run on GitHub-hosted runners. Checkout does not persist credentials. Action references use verified immutable commit SHAs.
- No AWS API, infrastructure plan/apply, external application API, or production data is accessed.
- The no-op placeholder has no checkout and no network/mutation command, and is restricted to successful pull request validation.

## Invariants and Impact

- Q10 is a Tier 1 documentation condition; this does not make GitHub Actions or deployment a Tier 1 requirement. Keep the existing statement that CI/CD is not inherently required for Tier 1.
- Python module docstrings appear before imports as required by Python semantics and the selected Google convention. The existing Go file-overview position after imports remains valid.
- Go does not use Python's `Args`/`Returns` structure. Every maintained named Go declaration uses a comment beginning with its identifier, including private and test declarations.
- All current Python source and tests use Google-style docstrings on modules and named declarations. Future languages retain their native documentation syntax; the Go/Python rules are not copied literally.
- The AST checkers only parse repository code; they do not execute Python or Go sources, invoke external services, or inspect learner data. They add no runtime dependency.
- Existing runtime behavior, application dependencies, Terraform, AWS state, learner data, and other planned apps remain unchanged.
- Existing uncommitted curriculum/app changes in the current worktree and shared Skills repository must not be reset, stashed, or staged as part of this change.
- ADR: [0006-github-actions-ci.md](../../../docs/adr/0006-github-actions-ci.md) records the user-approved workflow choice. GitHub Actions is used because the requested validation must run on the actual PR; a local-only check cannot prove the hosted workflow runs. A deploy provider is excluded because deployment is explicitly not authorized and this project does not use AWS.
- Sources: [Google Python Style Guide, §3.8](https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings), [Google Go Style Guide](https://google.github.io/styleguide/go/guide.html), [Go doc comments](https://go.dev/doc/comment), [GitHub Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use), and the user-provided Qiita article (flcn-x, 2021-01-30). The Qiita article is an older Python-specific summary; official current guidance takes precedence. Its general Google section layout is used only for Python. Its language preference is not adopted because it conflicts with the user's established Japanese-comment rule.

## Testing Strategy

- Add the linter configuration and run the relevant checks in their current form first to establish failures; add or improve comments only after identifying actual Q10 gaps.
- Python: add checker unit tests first for modules, public/private functions, async functions, nested functions, classes/methods, tests, generated/vendor exclusions, and parse failures. Run the checker and Ruff with the Google convention; add meaningful docstrings to all reported declarations.
- Go: add checker tests first for named types, standalone and grouped type declarations, functions/methods, private declarations, tests, missing/wrong-prefix comments, anonymous functions, generated/vendor exclusions, and parse failures. Run the checker and add meaningful comments to every reported declaration.
- Run `make -C apps/01-monolith check`, which includes both checkers and existing application validations; run the root plan/Python tests, Ruff lint/format, spec check, and documentation reference checks.
- Documentation: run the plan checks, root Python tests, Markdown link/format checks, and Kiro spec checker.
- Workflow: run `actionlint` against `.github/workflows/ci.yml`, inspect action SHAs and permissions, then open a PR and verify the actual GitHub Actions run. The PR's green status is the evidence for the hosted workflow.
- Do not run deployment, AWS, or infrastructure commands. Report those as intentionally out of scope, not as passed.
- Human review is required for comment accuracy, usefulness, and rationale. Automated checks cannot prove understanding or semantic quality.
