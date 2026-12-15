# Implementation Plan

- [x] 1. Add generator behavior tests before implementation
  - Test that the command creates a fresh temporary database through the application migration path and cleans it up on success and failure.
  - Test write mode, read-only check mode, deterministic file comparison, and reporting of missing, extra, and changed generated files.
  - Test explicit failures for unavailable `tbls`, migration initialization failure, and a nonzero `tbls` process result.
  - _Requirements: 2.1, 2.3, 2.5, 3.2, 3.3, 3.5_
- [x] 2. Implement the pinned schema-document generator
  - Add a small Go command that uses `store.Open` to apply the actual application migrations to a temporary SQLite database, then invokes pinned `tbls` using a local SQLite DSN.
  - Add the `tbls` configuration to exclude `schema_migrations` and generate Mermaid-capable schema documentation.
  - Add the fixed `tbls` release to the repository tool setup with official checksum verification; do not add it to the application runtime dependencies.
  - Ensure write mode stages complete output before replacing only the generated directory, while check mode never changes the worktree.
  - _Requirements: 2.1, 2.3, 2.5, 3.1, 3.2, 3.3, 3.5_
- [x] 3. Generate and link the 01 data model
  - Generate committed schema documentation and an ER diagram showing `books`, `loans`, their columns, and `loans.book_id` relationship.
  - Link generated content from `apps/01-monolith/docs/architecture.md` and `README.md`; keep hand-maintained explanation outside the generated directory.
  - Retain links and explanation for CHECK constraints, the partial unique index, and transactional behavior that the ER diagram does not encode.
  - _Requirements: 1.1, 1.3, 1.4, 2.2, 2.4_
- [x] 4. Add local check commands and shared standards
  - Add `make erd` and read-only `make erd-check`; include `erd-check` in `make check`.
  - Document the migration-as-source-of-truth workflow and the generated-versus-handwritten boundary in the shared project convention.
  - Update the Tier 1 diagram evidence and 01 project documentation; do not add implementation files or false completion status to 02-25.
  - _Requirements: 1.2, 1.3, 1.4, 3.1, 3.2, 3.3, 3.4, 4.2, 5.1, 5.2, 5.3, 5.4_
- [x] 5. Run the ERD check in the single GitHub Actions workflow
  - Complete or update the already-approved CI workflow plan rather than adding a second workflow; ensure pull requests and default-branch pushes run root checks and 01 `make check`.
  - Ensure CI installs pinned tools, runs the read-only synchronization check, and fails on stale output or migration/generator errors.
  - Keep workflow permissions least-privilege and prohibit automatic diagram writes, AWS/deployment credentials, infrastructure operations, and external API calls.
  - _Requirements: 4.1, 4.2, 4.3, 4.4_
- [x] 6. Validate the spec, diagram, and repository checks
  - Run the generator twice and compare outputs; verify both successful comparison and stale-artifact failure without worktree mutation.
  - Run `make -C apps/01-monolith check`, root plan/document checks, affected Python tests/lint/format, the Kiro spec checker, and the workflow linter.
  - Verify only approved generated and documentation files changed; report local checks separately from hosted CI status and leave AWS/deployment unrun.
  - _Requirements: 1.1, 1.2, 1.3, 2.1, 2.2, 2.3, 2.4, 2.5, 3.1, 3.2, 3.3, 3.4, 3.5, 4.1, 4.2, 4.3, 4.4, 5.1, 5.2, 5.3, 5.4_

検証記録（2026-12-15）: 引継ぎ後に一式の検査、2回生成の一致、実tblsによる古い生成物の拒否・非変更を確認。元のRedの順序は再現しておらず、過去のTDD履歴を新しく作ったとは扱わない。Hosted CIはtask 5で別途確認する。

Hosted検証（2026-12-15）: PR #1のhead `bfce11ce66316fb5ab78b7a627317192f58f12fa`に対する[GitHub Actions run 49459962662](https://github.com/maton369/architecture-practice/actions/runs/49459962662)で、Repository and 01 checksとNo deployment configuredがともにsuccess。全変更は内容別のコミットで保存し、元の作業ファイルを破棄せず保持している。
