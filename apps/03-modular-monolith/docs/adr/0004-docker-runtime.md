# ADR 0004: Dockerの単一appと専用volumeで03を実行する

- 状態: Docker/ローカル完結はユーザー指定済み。以下の具体構成はaccepted（2026-12-17設計/実装順序をユーザー承認）。
- 日付: 2026-12-17
- quality-tier: 1

## 背景

M4/16GBで同時稼働1教材を守り、依存・検査・実行の再現性と個別撤収を学ぶ。

## 検討した選択肢

- Docker Compose: 専用app/volumeとdev環境をまとめて停止・撤収でき、既存launcherへ接続できる。
- host Go/SQLite: 軽いがDocker必須というユーザー指示を満たさない。
- Kubernetes/複数DB/独立service: この教材の単一配置・同一DB Txへ不要な運用要素を増やす。

## 決定

dev/runtimeを分け、runtimeは非root・read-only rootfs・専用volumeだけ書込可能・cap削除。localhost:18003だけ公開し、runtime0.75GiB/1CPU、dev検査1GiBを出発点に実測する。依存/imageは土台で版/digestを固定する。01/02と同じlauncherの排他を拡張し、02を停止してから03を起動する。HTTP sessionや入力の秘密をコンテナログへ出さない。

AWSの参照は[既存Terraform](../../../../infra/terraform/labs/03-modular-monolith/main.tf)のapp EC2/EBSとSSM。新しい認証serviceやクラウド費用は増やさない。図やTerraformがあることを配備承認と扱わない。

## 影響

単一process停止で全moduleとsessionが停止する。image rollbackとDB restoreを区別する。destroyは03のvolume/生成領域だけを消し、共有imageのpruneや他教材の削除はしない。Dockerを独立hostや本番の完全隔離と同一視しない。
