# Requirements Document

## Introduction

01 Monolith は SQLite の番号付き SQL migration を `store.Open` から適用しているが、ER 図がなく、schema と図の同期も検査されていない。`make check` はある一方、現在の repository には GitHub Actions workflow が見当たらない。将来の教材を含む規約を定め、migration を正本として図を再生成し、変更漏れを CI で検出できるようにする。

ユーザーは2026-12-15に、プロジェクト規約へ ER 図を追加し、現在の schema と図の同期を CI で確かめ、migration file から自動生成する方式を調査するよう依頼した。今回はその要件案と方式調査を行い、要件の承認後に design と tasks を作成する。

## Requirements

### Requirement 1
**User Story:** As a learner, I want each project's persistent data model to be visible, so that I can understand the entities and their relationships.

#### Acceptance Criteria
1. WHEN a project has a relational schema THE SYSTEM SHALL provide a version-controlled ER diagram generated from that project's migrations.
2. WHEN a project uses a non-relational source of truth for persistent data THEN THE SYSTEM SHALL provide an appropriate generated or maintained data-model diagram instead of inventing relational entities.
3. THE SYSTEM SHALL document the diagram beside the project's architecture and data-flow material and identify the migration files as the schema source of truth.
4. THE SYSTEM SHALL keep generated diagram content separate from hand-maintained explanatory text so regeneration does not overwrite human-authored documentation.

### Requirement 2
**User Story:** As a maintainer, I want the diagram to reflect the schema produced by the application's migrations, so that it does not become an independently maintained and inaccurate model.

#### Acceptance Criteria
1. WHEN the diagram is generated THE SYSTEM SHALL first build an isolated temporary database by applying the project's migrations in the same order and through the same migration behavior used by the application.
2. THE SYSTEM SHALL generate the 01 Monolith ER diagram from its applied migration schema, including the `books` and `loans` entities, their columns, and the declared foreign-key relationship.
3. THE SYSTEM SHALL NOT use application production data, persistent learner data, or network-hosted database services to generate the diagram.
4. THE SYSTEM SHALL preserve migration-defined semantics that an ER diagram cannot express, such as checks and partial unique indexes, in the migration source and link or describe them in adjacent documentation.
5. IF a migration cannot be applied or schema introspection fails THEN THE SYSTEM SHALL fail generation with a non-zero result and an actionable error rather than emitting a success-shaped diagram.

### Requirement 3
**User Story:** As a contributor, I want a local regeneration command and a non-mutating check, so that I can update the diagram when schema changes.

#### Acceptance Criteria
1. WHEN a contributor runs the documented generation command THE SYSTEM SHALL deterministically update the committed ER diagram from the current migration set.
2. WHEN a contributor runs the documented check command THE SYSTEM SHALL compare freshly generated output with the committed diagram and succeed only when they match.
3. IF generated output differs from the committed diagram THEN THE SYSTEM SHALL fail the check, identify the stale generated artifact, and leave the worktree unchanged.
4. THE SYSTEM SHALL run the ER-diagram check from the existing 01 `make check` entry point without changing application runtime behavior.
5. THE SYSTEM SHALL test migration ordering, generation failure, deterministic output, and stale-diagram detection.

### Requirement 4
**User Story:** As a maintainer, I want schema/diagram drift to fail CI, so that pull requests cannot silently leave the ER diagram stale.

#### Acceptance Criteria
1. WHEN the repository CI checks a pull request or a push to the default branch THE SYSTEM SHALL run the 01 ER-diagram synchronization check.
2. IF the generated diagram differs from the committed artifact or a migration cannot be applied THEN THE SYSTEM SHALL fail the relevant CI check.
3. THE SYSTEM SHALL keep CI read-only with respect to the repository and SHALL NOT commit or rewrite generated files automatically.
4. THE SYSTEM SHALL run checks locally without AWS resources, deployment, external APIs, or production credentials.

### Requirement 5
**User Story:** As a maintainer, I want this requirement to apply consistently across the curriculum, so that every project has an understandable data model.

#### Acceptance Criteria
1. THE SYSTEM SHALL add the ER-diagram requirement to the shared project conventions and Tier 1 evidence criteria for applicable projects.
2. WHEN a project is planned or implemented THE SYSTEM SHALL state whether its data model is relational or non-relational, identify its schema source of truth, and identify how its diagram is generated or reviewed.
3. THE SYSTEM SHALL keep project-specific details in that project's documentation and avoid copying the full shared rule into every project plan.
4. THE SYSTEM SHALL apply current implementation changes only to the 01 Monolith and SHALL NOT add application implementations to unimplemented projects.
