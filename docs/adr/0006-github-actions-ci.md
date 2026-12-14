# 0006: GitHub ActionsでPRとmainの検査を実行する

- 状態: accepted
- 日付: 2026-12-14
- 品質 Tier: 1（CI/CD自体はTier 1必須条件ではない）

## 背景

GitHub上のPRでrootの計画・Python検査と01 monolithの`make check`が実行されることを確認する必要がある。手元のworktreeには未コミットの変更があるため、PRはclean worktreeから作成する。実デプロイ、AWS resource、credentials、production dataは対象外である。

01の`make check`が利用するTier補助checkerはprivateな共有Skills repositoryにある。GitHub-hosted runnerからprivate repositoryへアクセスするtokenを追加せずに同じ検査を動かせるよう、現在のchecker snapshotをrepository内へ置き、同期元commitを記録する。

## 検討した選択肢

- **A: GitHub Actions** — 長所: PR上で実行結果を確認でき、既存GitHub repositoryのbranch/PRフローに直結する。短所: workflowとrunner toolchainの保守が必要。
- **B: ローカル検査のみ** — 長所: workflowを持たずに済む。短所: hosted runnerやPR上の実行成功を検証できない。
- **C: 別のCI provider** — 長所: GitHub Actions以外の実行基盤を選べる。短所: provider、credentials、設定が増え、今回の検証範囲を超える。

## 決定

ユーザーが承認したとおりGitHub Actionsを用い、pull requestと`main`へのpushでGitHub-hosted runner上の検査を実行する。Actionはimmutable commit SHAで固定し、jobごとに必要最小限のpermissions、timeout、concurrency cancellationを設定する。PR検査が成功した場合だけ、実デプロイを行わないno-op placeholderを実行する。

01のTier補助checkerは`maton369/claude-skills` commit `6309fe3a984f7dee46fb8ba7604e67a80875521a`のsnapshotを`scripts/check_tier.py`として同梱する。`make check`はこのrepository-local checkerを優先し、private repository accessやsecretを必要としない。

## 影響

PR上でrootと01の検査結果を確認できる。runner toolchainとpinned Actionを更新する作業が必要になる。no-op placeholderはログを出すだけで、network access、credentials、resource mutation、deploymentを行わない。AWS利用やTier 1の完了を意味しない。

checker snapshotが共有Skills側で更新された場合は、同期元と差分を確認したうえで、明示的なrepository変更として更新する。CIはprivate Skills repositoryの状態に依存しない。
