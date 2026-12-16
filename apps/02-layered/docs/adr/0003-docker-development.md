# ADR 0003: 開発から実行までDockerを使う

- 状態: accepted（2026-12-15のDocker必須指示）。quality-tier: 1。

## 背景

ユーザーがDockerによる環境構築を必須とした。ホストのNode/npm環境の違いに依存せず、依存導入・型/lint/test・build・実行を再現する。

## 検討した選択肢

- Dockerの開発/実行stageとCompose: 同じ固定版をarm64/CIでも使える。image buildの時間と開発用ディスク容量が必要。
- ホストNode＋実行時だけDocker: 開発環境の差が残り、今回の指示を満たさない。
- Kubernetes: 複数教材の同時運用はしないため管理負担を増やす。

## 決定

Node公式26.12.1-bookworm-slimをmanifest digest `sha256:88e480776c6149ff1d098cd304f44bf18057fb5d284a3329b78162d29821e28c`で固定する（2026-12-15 registryでarm64/amd64を確認）。開発stageには型/lint/test/secret scan/Python検査を含め、実行stageにはbuild成果物と本番依存だけを置く。依存導入はignore-scriptsとlockfileを使う。ホストにappのnode_modulesを作らない。

## 影響

ホストはDocker・Make・既存の起動制御用Pythonだけを使う。Docker socketやhome/認証情報をコンテナへ渡さない。開発用の一時コンテナも02の資源として扱い、別教材起動時は拒否する。runtimeは512MiB、check用は一時的な1GiBを上限とする。ブラウザー自動操作用VMの隔離要件を、この開発コンテナで満たしたことにはしない。
