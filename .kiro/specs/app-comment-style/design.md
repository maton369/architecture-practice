# Design

## 1. Overview

Review the maintained code, tests, scripts, and configuration under `apps/01-monolith/` and bring their useful comments in line with the approved Japanese style. This is a documentation-only source change: runtime behavior, dependency versions, data, configuration values, and architecture stay unchanged.

The file overview, when it materially helps explain a file, is a multi-line block comment after imports and before declarations. Other comments are placed only at important contracts, domain invariants, trust boundaries, concurrency/transaction boundaries, or non-obvious operational settings. Existing English comments in scope are translated or rewritten when they remain useful; self-evident code and settings are not padded with comments.

## 2. Architecture

No application architecture changes. Review in dependency order:

1. `cmd/library`: process entry, lifecycle, backup/restore and health command boundaries.
2. `internal/web`: HTTP/session boundary, CSRF, browser-facing rendering and embedded assets.
3. `internal/library`: use-case permissions, validation, transaction and loan invariants.
4. `internal/store`: SQLite ownership, persistence constraints, migrations and snapshots.
5. Tests and scripts: explain file-level test purpose or safety constraints only where names and code do not already make them clear.
6. Configuration: annotate only security, lifecycle, resource, build or validation decisions that are not obvious from the setting itself.

## 3. Components and Interfaces

- Go files use Go comment syntax. Existing public Go documentation comments are retained as GoDoc-compatible `//` comments but rewritten in Japanese where useful. File overviews use `/* ... */` after the import block as explicitly requested.
- Test files receive explanations only for non-obvious fixtures, isolation, concurrency, or expected invariants; individual test steps are not narrated.
- Python and JavaScript scripts use their native comment syntax and retain existing command-line behavior.
- HTML templates, CSS, SQL migrations, Dockerfile, Compose YAML, Makefile, TOML, YAML lint configuration, `.gitignore`, and `.dockerignore` use their native comment forms. No comment is added to unsupported checksum data (`go.sum`) or generated/cache/build output.
- Configuration comments explain why a meaningful safety or operational boundary exists. They do not duplicate values or alter their interpretation.

## 4. Data Models

No data, schema, API, or configuration model changes. Existing contracts remain:

- The app is a local synthetic-data learning application.
- SQLite remains the sole store and its migration constraints remain unchanged.
- Only the configured loopback-published app is exposed by Compose.
- Existing container resource and privilege limits, tool versions, lint rules, and ignore behavior remain unchanged.

## 5. Error Handling

No executable error paths change. Comments that describe an error or denial condition must match the current implementation and tests. If the rationale cannot be verified from code, tests, or existing documentation, omit it rather than speculate.

## 6. Security

- 認可: Fixture identity remains server-side session state. The library layer enforces borrowing/catalogue permissions, and persistence scopes loan reads and returns to the member ID. Comments must not describe a fixture as production authentication. An unauthorized member accessing another member's loan remains denied.
- 返す項目: Templates render only the existing page view and store models; Go's `html/template` escapes stored strings. No response fields are added or implied.
- 取得量の上限: POST bodies remain capped at 8192 bytes, book lists remain capped at 100, and the in-memory request limiter retains its configured default/override behavior. No limit changes.

No security controls change. Review explanatory comments around CSRF, SQL transaction constraints, container permissions, loopback binding, ignored secrets, and secret scanning. Do not copy secrets or change allowlists, limits, routes, or access rules.

## 7. Invariants and Impact

- Preserve all executable tokens and configuration values; only comment text/placement may change.
- Never add comments that imply synthetic fixture identity is production authentication.
- Keep comments in Japanese, except identifiers, protocol names, and established technical terms.
- Place a file overview after imports and before the first declaration, using a block form where supported.
- Keep comments concise, natural, and non-repetitive. Do not force an overview into every file.
- Ignore already-existing unrelated working-tree modifications and build/cache artifacts.

## 8. Testing Strategy

1. Inspect each in-scope file and map comments to verifiable contracts or settings.
2. Make comment-only edits and inspect the diff for accidental executable/configuration changes.
3. Run `make -C apps/01-monolith check` to verify Go formatting, Go lint/vet/tests, secret scanning, dependency tidy state, boundaries, and the app's static Tier 1 checks.
4. Run root plan checks, Python lint/format checks, Python tests, and docs/spec reference checks as applicable.
5. Report static Tier 1 results separately from Q01 local lifecycle and Q09 human comprehension evidence. No automated check will be described as proof of the learner's understanding.
