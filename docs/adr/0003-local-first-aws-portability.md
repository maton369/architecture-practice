# ADR 0003: PC内完結とAWS対応Terraform

状態: 追加依頼を反映した計画上の決定（2026-12-14）。AWS作成・配備は未承認。

## 背景

利用者はクラウドを使わずこのPCで学び、AWSへも対応付けられる資源定義、図、Terraformを求めた。アプリの実装、依存導入、インフラ構築は依然として今回の範囲外。

## 選択肢

1. 全体をLocalStack等のAWS APIエミュレーターに載せる。AWS風APIは揃えられるが追加の重い依存・対応機能差・固有の保証差があり、すべてのアーキテクチャの本質を覆えない。
2. ローカルの実DB・実broker・実プロセスを維持し、最初のAWS対応先もEC2/EBSとする。図とTerraformを同じ実行group/通信表で対応させる。
3. 最初からRDS/SNS/SQS/ECSへ一斉に変更する。AWSの学びは増えるが、基盤とアプリの配信・永続化契約を同時に変えるため、直接移植ではなくなる。

## 決定

2を採る。25の独立Terraform rootと2つの小さいmoduleを用意する。24教材はnetwork/host/disk、12はLambda/S3/Logs/IAMの対応を示す。ローカルではAWS資格情報もエミュレーターも不要。AWSは実行予定なし。

Terraform moduleは同じnetwork・host・diskのまとまりを24回使うため切り出す。アプリ用の共通frameworkは作らない。Terraform stateは将来の学習者1人・教材ごとのlocal stateを想定し、PC内完結のためstate bucketは作らない。クラウドを実際に使い複数人運用するなら、先に暗号化とlockを備えたbackendへ変更する。state/planは秘密扱いでGitに含めない。

## 影響と不変条件

EC2上でDB/brokerの運用を自分で持つが、今回AWS運用をするわけではない。業務コードは維持可能な境界にし、host名・path・build target・adapterの差を[PORTABILITY.md](../PORTABILITY.md)へ残す。「Terraformがある」ことを「アプリまで配備済み」「完全互換」と扱わない。

資源定義だけでapplyできる部分と、AMI準備・artifact・mount・migrationという後続作業を分ける。アプリ実装なしで架空の起動成功を装わない。tenant/cell間に横方向のSG ruleや共有data diskを足さない。AWS provider導入・state作成・plan/apply/destroyは今回実行しない。

検証は標準Pythonの構造・文書検査と、将来実行するmock-providerのplanテストを用意する。Terraform実行本体がこの環境では選択されておらず、fmt/validate/test/tflintは未検証。依存の導入禁止を守り、検証済みの主張で埋めない。
