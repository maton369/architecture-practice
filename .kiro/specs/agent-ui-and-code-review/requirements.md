# Requirements Document

## Introduction

The 01 monolith has browser-facing HTML, synthetic fixture users, and CRUD/loan flows. Existing `make smoke` verifies HTTP responses without rendering or interacting with the UI. Go tests and configured lint verify behavior, formatting, dependency direction, and selected code metrics, but do not determine whether an important function has a useful rationale or contract comment.

The user approved using the locally installed Playwright on the host for this task only. This is a narrow, explicit exception to the repository's default prohibition on host browser automation; it does not change the default policy for future work. The workflow must use an ephemeral browser context, limit page requests to the local test app, and use a disposable database.

## Requirements

### Requirement 1
**User Story:** As a maintainer, I want the local UI exercised with Playwright, so that visible behavior is checked in addition to HTTP tests.

#### Acceptance Criteria
1. WHEN this task's explicitly approved Playwright run starts THE SYSTEM SHALL use a fresh browser context with no persistent user profile and SHALL restrict browser page requests to the local test app.
2. IF a future run lacks explicit approval for host browser automation and no compliant disposable VM is available THEN THE SYSTEM SHALL report the UI run as unverified and SHALL NOT fall back to another host-browser tool.
3. THE SYSTEM SHALL describe this task's host execution as an explicitly approved exception, not as satisfying the repository's disposable-VM isolation boundary.

### Requirement 2
**User Story:** As a learner, I want automated UI checks isolated from my saved exercise data, so that verification cannot alter my persistent database.

#### Acceptance Criteria
1. WHEN the UI workflow starts THE SYSTEM SHALL launch the app with a newly created temporary data directory rather than the Compose named volume or learner data directory.
2. WHEN the UI workflow finishes or fails THE SYSTEM SHALL stop the app and remove only the temporary database directory it created.
3. IF the temporary data directory cannot be created or the test app cannot bind its local address THEN THE SYSTEM SHALL fail explicitly before browser interaction.

### Requirement 3
**User Story:** As a maintainer, I want Playwright to exercise the rendered app, so that the primary user flows are checked as a learner sees them.

#### Acceptance Criteria
1. WHEN the test selects a synthetic user THE SYSTEM SHALL verify the selected identity is shown in the rendered page.
2. WHEN the test runs the catalogue flow THE SYSTEM SHALL navigate to a book detail, create a synthetic book, update it, and delete it through rendered forms.
3. WHEN the test runs the loan flow THE SYSTEM SHALL borrow a seeded book, view its loan detail, return it, and verify the returned state in the rendered page.
4. THE SYSTEM SHALL capture screenshots and a structured result summary in a temporary evidence directory covered by an explicit `.gitignore` rule.
5. IF a browser console error, failed app request, or assertion occurs THEN THE SYSTEM SHALL report it as a test failure with the affected flow.

### Requirement 4
**User Story:** As a maintainer, I want denied UI actions checked beyond hidden controls, so that presentation is not mistaken for authorization.

#### Acceptance Criteria
1. IF an unauthenticated user or a read-only fixture without permission attempts a book mutation THEN THE SYSTEM SHALL reject the request and leave the temporary database unchanged.
2. WHEN the read-only fixture views the catalogue and book detail THE SYSTEM SHALL omit write controls and show its read-only identity.
3. WHEN a different synthetic user requests another user's loan detail or return action THE SYSTEM SHALL deny access without exposing the loan data.

### Requirement 5
**User Story:** As a maintainer, I want UI evidence distinguished from learner evidence, so that automated checks do not overstate Tier 1 completion.

#### Acceptance Criteria
1. WHEN reporting the Playwright result THE SYSTEM SHALL distinguish rendered-UI evidence from the learner's own Q01/Q09 operation and comprehension.
2. THE SYSTEM SHALL NOT represent screenshots or automated assertions as evidence that the learner understood or completed the exercise.

### Requirement 6
**User Story:** As a maintainer, I want coding-standard checks to explain their limits, so that passing lint is not mistaken for semantic review.

#### Acceptance Criteria
1. WHEN the coding-standard workflow reports lint or tests THE SYSTEM SHALL state that they do not establish whether comments are useful, accurate, or explain why unless a specific configured rule checks that property.
2. WHEN reviewing important module entrypoints, domain rules, or transaction/concurrency boundaries THE SYSTEM SHALL assess comments for missing rationale/contracts, misleading claims, and paraphrases of code.
3. WHEN an important unit lacks a verified rationale or contract needed by maintainers THE SYSTEM SHALL add a concise, accurate comment rather than adding boilerplate to every function.
4. WHEN a review finds comment-quality concerns THE SYSTEM SHALL identify the location, evidence, and whether the concern belongs to machine checks or human review.

### Requirement 7
**User Story:** As a maintainer, I want the reusable workflows available across my workspaces, so that future agents apply the same safe UI and comment-review practices.

#### Acceptance Criteria
1. WHEN the workflow is implemented THE SYSTEM SHALL add a user-level Playwright UI review Skill and update the user-level maintainability guidance with the limits of automated comment-quality detection.
2. THE SYSTEM SHALL instruct future runs to follow the target repository's browser policy and obtain explicit authorization before any host-browser exception.
3. THE SYSTEM SHALL explain evidence handling, disposable data, failure reporting, and the difference between automated evidence and human comprehension.

### Requirement 8
**User Story:** As a maintainer, I want the existing product and verification boundaries preserved, so that this work does not introduce unrelated scope.

#### Acceptance Criteria
1. THE SYSTEM SHALL preserve the 01 monolith architecture, SQLite schema, synthetic-fixture-only scope, and single-product lifecycle contract.
2. THE SYSTEM SHALL NOT create or deploy AWS resources, implement other planned products, alter persistent learner data, or weaken existing checks.
3. WHEN verification completes THE SYSTEM SHALL report the results of relevant 01 checks, root checks, and documentation reference checks separately from unverified or inapplicable checks.
