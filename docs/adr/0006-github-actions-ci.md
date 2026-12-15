# 0006: Pull requestの検査にGitHub Actionsを使う

- 状態: accepted
- 日付: 2026-12-15
- 品質 Tier: 1

## 背景

01 Monolithにはローカルの `make check` があるが、PRやdefault branchへのpushで自動実行するGitHub Actions workflowがなかった。ユーザーはPR上でCIの動作を確かめるよう依頼し、deployは未実施・AWSは不使用と指定した。ローカル検査だけではGitHub上のworkflow起動や権限を確認できない。

## 検討した選択肢

- **A: GitHub Actions** — 長所: このrepoのPR・pushイベントに直接結びつき、Hosted runner上で検査できる。短所: GitHub Actionsへの設定と少量の実行時間が必要。
- **B: ローカルのみの検査** — 長所: 新しいCI providerを追加しない。短所: PR上でworkflowが実行されることを検証できず、依頼を満たさない。
- **C: 別のCI provider** — 長所: provider固有の機能を使える。短所: 新しいサービス依存を増やし、GitHub上のPR checkとしては余分な設定になる。

## 決定

**Aを採用する。** `.github/workflows/ci.yml` はpull requestと`main`へのpushで、root計画検査と01の `make check` を実行する。Actionは公式repositoryのimmutable commit SHAに固定し、jobごとに短いtimeout、PR単位のconcurrency cancel、read-only permissions、`persist-credentials: false` を設定する。PRでは検査成功後にtoken権限・checkoutがなく、通信commandを実行しないno-op jobを置き、deployを設定していないことを明示する。runner自体のnetwork隔離を保証する設定ではない。

## 影響

- 失敗した検査はPR checkを赤にし、ER図の生成物差分も01 `make check` 経由で検出する。
- workflowはGitHub-hosted runnerを使い、GitHub上のcontents readだけを許可する。repository secrets、AWS credentials、OIDC、production dataは使わない。
- deploy job、AWS resource、infrastructure applyは作らない。no-op jobはdeployの代替ではなく、何も変更しない。
- action/tool versionが更新されたときは、公式release・immutable SHA・checksumを確認して明示的に更新する。
- hosted CIの動作を証明するのは実際のGitHub Actions runだけであり、ローカルのactionlint成功はその代わりにならない。

## 参照

- [GitHub Actions workflow](../../.github/workflows/ci.yml)
- [ER図生成ADR](0007-generated-er-diagrams.md)
- [GitHub Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use)
