# Requirements Document

## Introduction

The 01-monolith application has a user-approved Japanese comment style modeled on the requested Chusen-Anna reference: useful module/file overviews, natural function contracts, and local explanations of non-obvious decisions. The overview in `cmd/library/main.go` is a multi-line block comment after imports. This style should be applied consistently to the remaining application code and configuration without adding comments that merely repeat what the code or setting already says.

## Scope

- Include maintained source code, tests, scripts, and application configuration under `apps/01-monolith/`.
- Exclude documentation prose and diagrams, generated build/cache files, and dependency checksum/lock data that has no useful comment surface.
- Preserve runtime behavior, application architecture, configuration values, and existing security boundaries.

## Requirements

### Requirement 1
**User Story:** As a maintainer, I want comments across the 01-monolith code and configuration to follow the agreed Japanese style, so that important behavior and constraints remain understandable.

#### Acceptance Criteria
1. WHEN a file needs an overview THE SYSTEM SHALL place it after imports and before the first declaration, using a multi-line block comment where the language supports that form.
2. WHEN an important function, test, or configuration boundary needs explanation THE SYSTEM SHALL describe relevant responsibility, contract, domain rule, rationale, or operational constraint in natural Japanese.
3. THE SYSTEM SHALL add comments only where they provide information not apparent from code, names, or configuration syntax, and SHALL NOT mechanically document every file, function, or setting.
4. THE SYSTEM SHALL follow the target language's comment syntax and conventions; it SHALL NOT copy Go comment syntax into other formats.
5. THE SYSTEM SHALL NOT modify behavior, interfaces, schemas, configuration values, or security controls as part of this comment-only change.
6. IF a proposed comment implies that an unauthorized or invalid action is accepted THEN THE SYSTEM SHALL reject or rewrite the comment to match the existing denial behavior, without changing that behavior.
7. IF a user without permission attempts to access or change another member's loan THEN THE SYSTEM SHALL preserve the existing denial and owner-scoped response behavior.

### Requirement 2
**User Story:** As a maintainer, I want configuration files included in the review, so that important operational and security settings are not left unexplained.

#### Acceptance Criteria
1. WHEN a supported configuration file contains non-obvious operational, security, lifecycle, or resource-limit settings THE SYSTEM SHALL add concise Japanese explanations at the relevant boundary.
2. IF a file format does not support comments, or a comment would only restate the setting THEN THE SYSTEM SHALL leave the file unchanged and record it as reviewed.
3. THE SYSTEM SHALL preserve configuration semantics and validate supported files with the existing repository checks.

### Requirement 3
**User Story:** As a maintainer, I want the app's Tier 1 checks rerun after the review, so that the comment updates do not hide regressions or overstate completion.

#### Acceptance Criteria
1. WHEN verification completes THE SYSTEM SHALL run the 01-monolith `make check` and applicable root plan, Python lint/format, and test checks.
2. WHEN reporting Tier 1 THE SYSTEM SHALL distinguish automated static checks from Q01/Q09 human operation and comprehension evidence.
3. THE SYSTEM SHALL report checks that were not run, are not applicable, or remain human-unverified separately from passing checks.
