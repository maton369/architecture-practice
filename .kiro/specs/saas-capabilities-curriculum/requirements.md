# Requirements Document

## Introduction

既存の25教材はアーキテクチャと業務ドメインを学ぶ計画だが、主要リソースのCRUD以外の操作契約、SaaS共通機能の配分、テナント分離、失敗時の演習、学習完了の説明条件に不足がある。全計画を、業務に適したWebサービス機能と設計パターンを段階的に学べる形へ更新し、過剰設計を避けながら教材間の重複と未学習項目を検証する。

ユーザーは2026-12-14に「マルチテナントは教材全体で必須」を、全25教材をtenant-awareにし、05 Pool・06 Bridge・07 Silo・11 Cellで分離方式を深く学ぶ方針として承認した。今回は計画・資料とその検査だけを対象とし、アプリケーション、依存パッケージ、インフラは実装・構築しない。

2026-12-16のユーザー指示で01は現状の簡素な基準教材として維持し、追加のtenant-aware要件を遡及実装しない。02〜25には共通の最小機能とtenant境界を適用する。01のテナント分離は実装済み・検証済みと扱わない。 計画作成時の全25という以下の条件は、この明示例外を適用して読む。

## Requirements

### Requirement 1
**User Story:** As a learner, I want every project to exercise a complete minimum business-resource contract, so that I can learn more than basic CRUD.

#### Acceptance Criteria
1. WHEN a project plan defines its primary business resource THE SYSTEM SHALL specify create, read, update, and delete operations, or document the architecture-specific equivalent when ordinary CRUD conflicts with its design, such as append-only event commands and projections.
2. WHEN a project plan defines resource retrieval THE SYSTEM SHALL specify listing, search, filtering, sorting, and bounded pagination with a stable ordering contract.
3. THE SYSTEM SHALL specify input validation, explicit error handling, durable state, and at least one domain-specific business operation for every project.
4. THE SYSTEM SHALL preserve existing domain and architectural learning goals while adding the minimum contract; it SHALL NOT treat generic CRUD as a substitute for the domain operation.
5. IF an operation is not applicable because of the architecture or domain THEN THE SYSTEM SHALL explain the reason and name the equivalent learner-visible behavior that meets the same business need.

### Requirement 2
**User Story:** As a learner, I want tenant boundaries to be present in every project, so that I can understand how architecture choices affect SaaS data isolation.

#### Acceptance Criteria
1. THE SYSTEM SHALL update all 25 project plans so the primary business data is tenant-aware and its read/write paths enforce the tenant boundary using an architecture-appropriate mechanism.
2. WHEN a project exercises tenant behavior THE SYSTEM SHALL provide at least two synthetic tenants and an explicit cross-tenant read/write denial exercise that checks both returned data and persistent side effects.
3. IF a request supplies a tenant identifier that is not established by trusted local identity or membership context THEN THE SYSTEM SHALL NOT treat that value as authorization.
4. IF a user from one tenant attempts to read or mutate another tenant's resource THEN THE SYSTEM SHALL deny the operation, reveal no other-tenant data or existence through the result, and leave protected state unchanged.
5. THE SYSTEM SHALL retain 05 Pool, 06 Bridge, 07 Silo, and 11 Cell as the focused comparison of their respective isolation boundaries and trade-offs; the other projects SHALL include only the tenant mechanisms needed to make their own architecture and domain concrete.
6. THE SYSTEM SHALL use synthetic local identities and data only; it SHALL NOT require an external identity provider or real tenant data.

### Requirement 3
**User Story:** As a learner, I want SaaS and distributed-system patterns assigned to suitable projects, so that I can see why and when each pattern is useful.

#### Acceptance Criteria
1. THE SYSTEM SHALL provide a portfolio-wide mapping from each requested pattern to one or more learning projects, including data aggregation and batch work; import/export; soft delete and restore; data versioning; authentication and authorization; RBAC/ABAC; Pool/Bridge/Silo tenancy; tenant isolation; rate limiting; audit logs; CQRS; state machines; approval workflows; transactions; optimistic and pessimistic locking; idempotency; mutual exclusion; eventual consistency; Saga and compensation; Transactional Outbox; synchronous and asynchronous processing; REST and gRPC; Pub/Sub; queues; background and scheduled jobs; WebSocket and SSE; local-only webhooks; retry/backoff; timeout and circuit breaker; Dead Letter Queue; cache and invalidation; connection pooling; database indexes; load balancing; horizontal scaling; feature flags; plugin mechanisms; and failure isolation.
2. WHEN a pattern is assigned THE SYSTEM SHALL state the project, the domain or architectural need that motivates it, the smallest learning implementation, and the trade-off or failure mode to experience.
3. THE SYSTEM SHALL distinguish patterns that are implemented from concepts only compared, and SHALL NOT force every pattern into every project.
4. WHEN a requested pattern conflicts with event sourcing or another architecture's core invariant THEN THE SYSTEM SHALL map an equivalent operation or explicitly compare the mismatch rather than imposing conventional CRUD.
5. WHEN research identifies an important omitted web-service pattern THE SYSTEM SHALL either add it to the mapping with a rationale and source or record why it is out of scope.
6. THE SYSTEM SHALL include source evidence for pattern guidance and adoption examples, distinguishing official guidance, company-reported adoption, and sample implementations without claiming they are equivalent.

### Requirement 4
**User Story:** As a learner, I want to observe normal and failure behavior and explain the design, so that I can make changes without relying on an AI agent.

#### Acceptance Criteria
1. WHEN a project uses a pattern THE SYSTEM SHALL include a suitable hands-on procedure for its normal path and at least one relevant failure or denial path, such as concurrent updates, duplicate requests, communication failure, or unauthorized access.
2. WHEN a project teaches an architecture choice THE SYSTEM SHALL make both its benefit and its cost or limitation observable in the exercise.
3. THE SYSTEM SHALL define a major-flow sequence diagram for every project, covering the primary operation and the relevant persistence, authorization, or asynchronous boundary.
4. THE SYSTEM SHALL define project-specific learning evidence that lets the learner explain why the architecture was selected, what changes under an alternative, the request path, module responsibilities and dependencies, where consistency and security are enforced, failure behavior, and how to modify the feature without AI.
5. THE SYSTEM SHALL distinguish automated checks from learner-performed operation and comprehension; passing tests alone SHALL NOT count as proof of learning completion.

### Requirement 5
**User Story:** As a maintainer, I want common requirements stated once and project plans to show only meaningful differences, so that the curriculum stays consistent and maintainable.

#### Acceptance Criteria
1. WHEN the plan is updated THE SYSTEM SHALL add or update a shared curriculum contract, a 25-project architecture/domain/feature mapping, each project's minimum feature requirements, pattern destinations, major sequence diagrams, normal and abnormal exercises, completion conditions, and prioritized implementation order.
2. THE SYSTEM SHALL place cross-project rules in one shared location and keep each individual architecture plan focused on its domain-specific requirements, architecture-specific mechanisms, and differences from the shared contract.
3. THE SYSTEM SHALL review all 25 plans for missing requested capabilities, duplicate exercises that add no new learning, conflicts with current architecture goals, and unmotivated additions.
4. WHEN an implementation order or project priority changes THE SYSTEM SHALL explain prerequisite relationships and preserve the existing one-project-at-a-time learning and lifecycle approach.
5. THE SYSTEM SHALL keep the existing 25 domains unless a documented, evidence-backed change is necessary to meet these requirements.

### Requirement 6
**User Story:** As a learner, I want the expanded curriculum to remain feasible and safe to run locally, so that I can complete it without external services or uncontrolled cost.

#### Acceptance Criteria
1. THE SYSTEM SHALL preserve the MacBook Pro M4 with 16 GB memory as the target, prefer local execution, keep dependencies and infrastructure minimal, and avoid requiring external APIs or external SaaS.
2. THE SYSTEM SHALL include AWS architecture diagrams where applicable but SHALL NOT create, deploy, or modify AWS resources without separate explicit approval.
3. THE SYSTEM SHALL preserve the constraint that only one project runs at a time and define how each project can be stopped and its own generated data and resources removed independently.
4. THE SYSTEM SHALL NOT expand scope into application implementation, package installation, or infrastructure construction during this planning change.
5. IF a proposed pattern cannot be meaningfully demonstrated within the local resource or external-service constraints THEN THE SYSTEM SHALL use a bounded local simulation or document the limitation rather than introduce a prohibited dependency.

### Requirement 7
**User Story:** As a maintainer and learner, I want the updated plan's completeness and completion criteria verified, so that omissions and unverified assumptions are visible.

#### Acceptance Criteria
1. WHEN the plan update is complete THE SYSTEM SHALL verify that all 25 projects meet the shared minimum resource and tenant-aware requirements, every requested pattern has a disposition and learning destination, and every required project deliverable is present.
2. THE SYSTEM SHALL review overlap and gaps across the curriculum and report unresolved items separately from verified coverage.
3. WHEN sources are used THE SYSTEM SHALL provide working references and identify whether each is official guidance, a company report, or a sample; it SHALL NOT present an unverified claim as an adoption fact.
4. WHEN static plan checks or tests are applicable THE SYSTEM SHALL run them and report exact results, including checks not run or human-only evidence that remains outstanding.
5. THE SYSTEM SHALL preserve the distinction between curriculum-plan completion, application implementation status, and the learner's own completion of each project.

### Requirement 8
**User Story:** As a learner, I want 03以降で実際のローカルログインを体験したい, so that 合成利用者の選択だけに認証を隠さず認可との違いを学べる。

2026-12-17ユーザー指示により追加。既存01/02には遡及しない。各アプリの内部設計と実装は着手時に具体化する。

#### Acceptance Criteria
1. THE SYSTEM SHALL 03〜25の全個別計画から共通のローカルログイン契約を参照し、利用者名/password検証・logout・sessionの回転/失効・認証後のtenant/role認可・拒否試験を最低要件にする。
2. THE SYSTEM SHALL 外部認証を使わず、合成accountと安全な既存password KDFを利用する。CLIと内部workerの主体も区別し、認証のためだけに不要なDB/共通認証serviceを増やさない。
3. THE SYSTEM SHALL 業務画面とは別に最小のログイン画面1枚を許可し、会員登録・メール・実顧客・実password・公開認証基盤へ範囲を広げない。
4. WHEN 計画から03以降のログイン契約参照が欠落する THE SYSTEM SHALL 静的検査と負例試験で検出する。文書や参照検査の成功をアプリの認証実装・Tier達成と扱わない。
