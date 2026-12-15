# Requirements Document

## Introduction

このリポジトリには、Python・Go等の言語別doc comment規約を明文化していない。既存のCI workflowもなく、変更がPR上で自動検証されるか確認できない。コードコメントは日本語を標準とする既存方針を維持し、PythonにはGoogle Python Style Guideのdocstring形式、GoにはGoのdoc comment慣習を適用する。Qiita記事は2021年のPython向け解説として扱い、現在のGoogle公式資料と照合する。

ユーザーは2026-12-14に、コーディング規約をCLAUDE.md・AGENTS.md・Skillsへ反映し、CI/CDの動作を確かめるPRを作成するよう依頼した。デプロイとAWS利用は今回行わず、PR上の検査と、選択された場合の明示的なno-op placeholderだけを対象とする。

## Requirements

### Requirement 1
**User Story:** As a maintainer, I want language-appropriate documentation comments, so that API contracts and rationale are clear without boilerplate.

#### Acceptance Criteria
1. THE SYSTEM SHALL document Python docstrings using the current Google Python Style Guide: triple-double-quoted strings, concise summary, optional explanatory paragraph, and applicable `Args`, `Returns`, `Yields`, and `Raises` sections.
2. THE SYSTEM SHALL avoid repeating type information already expressed by Python annotations unless clarification is needed, and SHALL omit empty or inapplicable sections.
3. THE SYSTEM SHALL use idiomatic Go doc comments for Go declarations and SHALL NOT impose Python-only `Args`/`Returns` headings on Go code.
4. THE SYSTEM SHALL preserve this repository's Japanese explanatory-comment convention, despite the Qiita article's language preference note.
5. THE SYSTEM SHALL document every named function, method, and type in maintained first-party Python and Go source and test files in the current repository, including unexported declarations.
6. WHEN a Go comment documents an exported declaration THE SYSTEM SHALL start it with the declared symbol's name and explain its behavior or returned value in a complete, accurate sentence.

### Requirement 2
**User Story:** As a contributor, I want doc-comment rules in repository instructions and reusable Skills, so that future changes apply the same conventions.

#### Acceptance Criteria
1. THE SYSTEM SHALL update the root AGENTS.md and applicable 01 CLAUDE.md/AGENTS.md without duplicating the full language reference in every file.
2. THE SYSTEM SHALL extend the relevant `readable-code` and `human-maintainability` Skills with language-specific documentation conventions, the Japanese-language rule, complete declaration coverage for current Python and Go code, and the limits of automated semantic comment checks.
3. THE SYSTEM SHALL update `docs/CODING_STANDARDS.md` with the normative rules, verified sources, and the distinction between mechanical lint checks and human review.
4. WHEN a declaration is documented THE SYSTEM SHALL use meaningful Japanese text in the language's idiomatic documentation form, describing responsibility, behavior, contract, rationale, or test scenario without merely paraphrasing code or adding boilerplate.
5. THE SYSTEM SHALL retain pre-existing edits in the shared Skills repository and integrate additions without discarding unrelated content.

### Requirement 3
**User Story:** As a learner, I want documentation comments to be an explicit Tier 1 completion condition, so that important APIs are understandable before an application is declared complete.

#### Acceptance Criteria
1. THE SYSTEM SHALL add a Tier 1 criterion Q10 for documentation comments alongside Q01-Q09.
2. WHEN a Tier 1 application contains Python code THE SYSTEM SHALL require Google-style docstrings on every maintained named class, function, and method in implementation and test files, with applicable sections and no redundant annotation types.
3. WHEN a Tier 1 application contains Go code THE SYSTEM SHALL require idiomatic Go doc comments on every maintained named type, function, and method declaration, beginning with that declaration's identifier; this applies to private declarations and test code as well as exported API.
4. THE SYSTEM SHALL configure static checks to detect missing or malformed documentation comments for all maintained Python and Go declarations; both checks SHALL run in the relevant standard check target and CI.
5. THE SYSTEM SHALL keep semantic review of rationale, accuracy, and useful private-contract comments separate from machine lint results.
6. WHEN an existing application is assessed for Tier 1 THE SYSTEM SHALL remediate applicable Q10 gaps before recording Tier 1 completion.
7. WHEN a maintained Go type, function, or method declaration has no attached documentation comment or its comment does not begin with its identifier THE SYSTEM SHALL fail the Go documentation check and report the source location.
8. WHEN a maintained Python class, function, or method has no Google-style docstring THE SYSTEM SHALL fail Python lint and report the source location.

### Requirement 7
**User Story:** As a maintainer, I want new languages to inherit documentation-comment enforcement, so that future code remains understandable as the curriculum expands.

#### Acceptance Criteria
1. WHEN a new implementation language is introduced THE SYSTEM SHALL define its idiomatic documentation form, declaration coverage, exclusions, and static-check approach in the shared coding standard and relevant Skills before or with its first implementation.
2. WHEN a language supports static detection of missing declaration documentation THE SYSTEM SHALL run that check in the language's standard app check and CI without adding unnecessary runtime dependencies.
3. WHEN documentation coverage cannot be reliably checked mechanically THE SYSTEM SHALL record the limitation and retain human review as an explicit requirement rather than claiming automated coverage.
4. THE SYSTEM SHALL preserve language-specific conventions and SHALL NOT impose Go or Python doc comment syntax on other languages.

### Requirement 4
**User Story:** As a maintainer, I want GitHub pull requests to run repository checks automatically, so that CI behavior can be verified before deployment is designed.

#### Acceptance Criteria
1. WHEN a pull request targets the default branch or a commit is pushed to it THE SYSTEM SHALL run the applicable root plan/document checks and the 01 monolith checks.
2. THE SYSTEM SHALL use a GitHub-hosted runner, explicit job timeout, workflow concurrency cancellation for superseded CI runs, and least-privilege token permissions.
3. THE SYSTEM SHALL NOT use deployment credentials, AWS authentication, infrastructure apply, external application APIs, or production data.
4. THE SYSTEM SHALL NOT deploy any application or create AWS resources.
5. IF a no-op deployment placeholder is enabled for this PR validation THEN THE SYSTEM SHALL label it as a non-deployment step, gate it after successful checks, and perform no network access or mutation.
6. THE SYSTEM SHALL leave dependency versions and application runtime behavior unchanged unless an existing check proves a narrowly scoped prerequisite is required.

### Requirement 5
**User Story:** As a contributor, I want an actual pull request to exercise the workflow, so that successful local checks are not mistaken for GitHub Actions validation.

#### Acceptance Criteria
1. THE SYSTEM SHALL create a feature branch, commit only the scope approved for this task, push it, and open a PR against the repository default branch.
2. WHEN the PR is opened THE SYSTEM SHALL verify that the expected GitHub Actions checks start and report their actual status.
3. IF a workflow fails or remains queued THEN THE SYSTEM SHALL report the exact outcome and shall not claim CI success.
4. THE SYSTEM SHALL preserve existing uncommitted repository and shared-Skills changes that are outside the approved PR scope.

### Requirement 6
**User Story:** As a maintainer, I want an investigation prompt for GPT, so that later review can assess CI/CD risks and improvements without authorizing deployment.

#### Acceptance Criteria
1. THE SYSTEM SHALL provide a reusable prompt that asks GPT to inspect the actual workflow files, project checks, triggers, permissions, action pinning, supply-chain risks, cancellation, timeouts, secrets, and failure reporting.
2. THE SYSTEM SHALL instruct the reviewer to distinguish verified evidence from recommendations, cite file paths/lines and official sources, and avoid inventing files or capabilities.
3. THE SYSTEM SHALL state that deployment and AWS are out of scope for this project and that no AWS resources or credentials may be used.
4. THE SYSTEM SHALL report any review limits, including unavailable GitHub run evidence or unverified deployment behavior.
