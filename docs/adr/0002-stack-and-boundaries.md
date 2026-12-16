# ADR 0002: 最小技術と実行境界

状態: 計画の推奨判断（2026-12-14）。バージョン固定・導入は実装時。

## 背景

小さい教材で、依存・通信・保存の実体を隠さず、ホスト16GBに収める。ライブラリ仕様・arm64対応は実装開始時に再確認する。

## 選択肢と決定

| 層 | 候補1 | 候補2 | 推奨と理由 |
| --- | --- | --- | --- |
| HTTP・業務 | Go net/http・html/template | TypeScript＋Node HTTP | Go。ビルド成果物と呼出経路が単純。画面境界を扱う22ではTS |
| フロント | HTMLフォーム＋最小JS | React SPA | HTML。UI学習が目的でなく状態管理やbundlerを増やさない。22はTSのWeb Components |
| 単体保存 | SQLite＋modernc.org/sqlite | PostgreSQL＋pgx | 原則SQLite。共有DB・ロール・RLS・schemaが本質の04/05/06だけPostgreSQL |
| SQLアクセス | database/sql・pgxと明示SQL | ORM | 明示SQL。Tx、tenant条件、競合の所在を直接読む |
| 非同期 | NATS JetStream | RabbitMQ | JetStream。単一小サーバーでdurable／fan-outを体験。単純Go channelだけでプロセス境界を代用しない |
| 画像変換 | Go image/png/jpeg | TS＋Sharp | Go。PNG/JPEGの固定縮小で十分、ネイティブ画像依存を増やさない |
| 分散メモリ | Apache Ignite 2＋Java | Goで独自grid／Redisを1台 | Ignite。複製・配置・Txを実体験する必要がありJava例外に合理性がある。Redis1台や自作mapは代替にならない |
| 実行 | 教材別Compose | Kubernetes | Compose。クラスタ運用が目的でない。24はJVM2ノードに制限 |
| AWS参照配置 | 同じGo/TS・PG・NATSをEC2へ | PG→RDS、NATS→SNS/SQSへ即変更 | 前者。基盤とアプリ契約を一度に変えない。12だけhandler＋S3 adapterへ対応する参照module |

## 影響と不変条件

独立アプリ間で別サービスのDBを読まない。04だけは共有DBによる結合自体を学ぶ。Java/JVMは24のみで他へ伝播させない。キュー、キャッシュ、DIライブラリは既定で追加しない。AWS構成図とTerraformは参照定義。Terraformはnetwork・host・disk、12の関数等を表すが、AMI準備・アプリ配備・DB初期化は今回作らない。[ADR 0003](0003-local-first-aws-portability.md)で移植境界を固定する。計画から技術を変える際は本書と各教材の契約を同時に直す。

## 02のユーザー指定による例外（2026-12-15）

01と異なるstackを学ぶため、02はTypeScript/Node.js/Hono/Node標準SQLiteへ変更した。[02 ADR](../../apps/02-layered/docs/adr/0001-typescript-hono.md)と承認済みdesignを参照する。他教材の言語をこの変更で一括変更しない。新規の環境構築はDocker必須という追加指示も適用する。
