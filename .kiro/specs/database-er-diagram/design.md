# Design Document

## Overview

Generate and check 01's schema documentation from the SQLite schema actually created by the application's migration code. The generator will initialize an isolated temporary database through `store.Open`, ask the pinned `tbls` binary to document that database in Mermaid-capable Markdown, and either write the generated artifacts or compare them with the committed artifacts.

The shared rule applies ER diagrams to relational projects and an appropriate data-model diagram to non-relational projects. Current code changes are limited to 01. GitHub Actions is not currently present; the existing approved CI plan in `.kiro/specs/google-docstrings-and-ci/` already intends to run 01 `make check` on pull requests and default-branch pushes. This feature adds drift detection to that check rather than creating a second workflow design.

## Architecture

```mermaid
flowchart LR
    M[01 migrations] --> O[store.Open]
    O --> T[(temporary SQLite database)]
    T --> B[tbls]
    B --> G[temporary generated schema docs]
    G -->|make erd| D[apps/01-monolith/docs/schema]
    G -->|make erd-check| C{same files and bytes?}
    D --> C
    C -->|match| P[make check succeeds]
    C -->|different or generation error| F[make check fails]
    P --> CI[existing planned GitHub Actions CI]
```

The Go generator command creates a private temporary directory, initializes the schema using the application's existing `store.Open` migration path, closes the database, invokes `tbls` against that local database, and removes all temporary data on exit. It never opens the learner's `.data` database. `make erd` replaces only the generated schema-document directory; `make erd-check` generates to a temporary output directory and performs a read-only comparison. `make check` runs `make erd-check`.

The CI path is `GitHub Actions -> 01 make check -> ERD drift check`. The repository currently has no workflow file; the already-approved [GitHub Actions CI specification](../google-docstrings-and-ci/design.md) plans the single workflow, including its triggers, permissions, and runner setup. This implementation will complete that planned workflow if it is still absent and ensure it runs the updated app check; it will not create a second workflow. CI must not rewrite generated files or add a deployment stage. A hosted CI result remains unverified until the workflow is added and run.

## Components and Interfaces

| Component | Responsibility |
|---|---|
| `apps/01-monolith/cmd/schema-docs` | Create the temporary migrated SQLite database, invoke `tbls`, safely write or compare generated output, and report actionable failures |
| `apps/01-monolith/.tbls.yml` | Exclude the internal `schema_migrations` bookkeeping table; the generator selects Mermaid output with the `tbls doc` flag |
| `apps/01-monolith/docs/schema/` | Contain only generated schema documentation and the Mermaid ER diagram; do not hand-edit |
| `apps/01-monolith/Makefile` | Expose `erd`, `erd-check`, and run `erd-check` from `check` |
| `scripts/setup_go_tools.py` | Install a pinned `tbls` release in the repository tool cache and verify its official checksum, following the existing tool installation pattern |
| `docs/COMMON.md` and `docs/QUALITY_TIER1.md` | State the shared data-model diagram convention and the evidence expected for relational projects |
| `apps/01-monolith/docs/architecture.md` and `README.md` | Link the generated ERD and explain that migrations are the source of truth; retain hand-written constraints and behavior explanations here |
| `.kiro/specs/google-docstrings-and-ci/` | Keep its already-planned GitHub Actions workflow as the sole CI workflow design; complete it if absent and ensure it runs the updated `make check` |
| `docs/adr/0007-generated-er-diagrams.md` | Record the proposed `tbls` choice and alternatives; `0006` is reserved by the existing CI plan |

The generator command has two explicit modes: write the checked-in generated output, or check without modifying tracked files. A nonzero exit reports migration, tool invocation, comparison, or filesystem errors. It does not silently substitute an empty diagram.

## Data Models

The generated ERD models only application tables and declared foreign keys. For 01 this means `books` and `loans`, including the `loans.book_id` relationship. The internal `schema_migrations` table is excluded from the learner-facing model.

ER diagrams do not replace the migration contract. `CHECK` constraints, the partial unique index on active loans, seed behavior, and transactional rules remain defined by [0001_library.sql](../../../apps/01-monolith/internal/store/migrations/0001_library.sql) and explained in adjacent hand-written documentation. No application schema or persistent learner data is changed.

Generated files live under a dedicated directory and are treated as build output checked into version control. The generator compares both relative file names and file contents, so missing, extra, or stale generated artifacts fail the check.

## Error Handling

- Failure to create or initialize the temporary database, apply migrations, close it, invoke `tbls`, parse generated output, write artifacts, or compare output fails with a nonzero exit and the originating error.
- `erd-check` never repairs or rewrites a stale artifact. It reports the changed, missing, or unexpected generated file and instructs the contributor to run `make erd`.
- `erd` writes only after complete generation succeeds; partial output is staged in a temporary directory before replacing the generated directory.
- Missing `tbls` is an explicit setup error. `make setup` installs the pinned tool; generation and checks do not download packages or contact external services.

## Security

- 認可: 対象外（理由: ローカルのschema文書を生成する開発用コマンドで、利用者・tenantデータを扱わない）。生成元DBは毎回新規の一時DBに限り、既存 `.data`・snapshot・本番DBへ接続しない。
- 返す項目: テーブル、列、型、primary/foreign keysなどschema metadataのみ。seed rowや保存済みデータは図・生成文書へ出力しない。
- 取得量の上限: 現時点の01 schemaのみを処理する。ネットワーク通信、AWS credentials、外部API、deploy secretsは使わない。
- CI receives only repository read access and runs the check mode. It does not change repository files or use deployment permissions.

## Invariants and Impact

- Migrations remain the schema source of truth; the diagram is generated and must not become a second manually maintained schema.
- Temporary databases are created from the same migration implementation used by the app and are removed after the command finishes.
- The check mode is read-only with respect to the worktree and persistent learner data.
- Existing application runtime behavior and dependencies remain unchanged. `tbls` is a development/check tool installed outside the application's Go module.
- Only the implemented 01 Monolith is changed. Future plans receive the shared convention but no application implementation.
- The planned GitHub Actions workflow must be completed and run; until a hosted run succeeds, local checks do not prove hosted CI.
- The ERD cannot communicate every SQL invariant. Migration links and surrounding architecture documentation remain necessary.
- ADR: [0007-generated-er-diagrams.md](../../../docs/adr/0007-generated-er-diagrams.md) records the accepted tool choice. ADR 0006 is reserved for the GitHub Actions CI decision in the existing CI specification.

## Testing Strategy

- Test the generator command's write and read-only check modes, stable output comparison, missing/extra/changed files, temporary database cleanup, missing `tbls`, migration errors, and a nonzero `tbls` exit.
- Run the command twice and verify byte-identical generated output.
- Verify the output includes the two application tables and FK relationship while excluding `schema_migrations`; verify the migration's non-ER constraints remain documented by links.
- Run `make erd-check` and the full 01 `make check`; confirm check mode leaves `git status` unchanged.
- Validate the GitHub Actions integration through the existing workflow once it exists. A local green result is not reported as hosted CI success.
- Run root plan/spec/document checks affected by the common convention. No deployment, AWS, or application runtime changes are part of validation.

## Sources

- [tbls official README](https://github.com/k1LoW/tbls): database documentation generation, SQLite DSN, Mermaid ER format, and CI `tbls diff` guidance.
- [SchemaCrawler diagramming](https://www.schemacrawler.com/diagramming.html): an alternative that supports SQLite input and Mermaid templates.
- [ADR 0007](../../../docs/adr/0007-generated-er-diagrams.md): trade-offs and decision record.
