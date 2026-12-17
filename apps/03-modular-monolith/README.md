# 03 モジュラーモノリス: 店舗管理EC

Rust＋Axum＋rusqlite＋SQLiteの学習用アプリです。商品・在庫・注文を別crateへ分け、公開APIを同じTransactionへ束縛します。ローカルpasswordログイン、店舗A/Bとeditor/viewer、商品CRUD、注文・取消し・履歴非表示、検索・filter・sort/pageを扱います。実装とローカル技術検証を実施しました。本人の理解・操作は未確認で、Tier 1総合完了とは判定していません。実施範囲は[品質記録](docs/quality.md)を参照してください。

読む順番: [文具卸の事業設定](docs/discovery/README.md) → [構成図](docs/architecture.md) → [Code Tour](docs/code-tour.md) → [要件](.kiro/specs/commerce/requirements.md)・[設計](.kiro/specs/commerce/design.md) → [ADR](docs/adr/)。事業設定は学習用の仮説で、月額課金や顧客調査の実施を意味しません。GoからRustへの変更はユーザー選択による[ADR 0005](docs/adr/0005-rust-backend.md)を参照してください。

## Dockerで始める

親リポジトリをcloneした状態で、別教材を停止してからこのディレクトリで実行します。hostへのRust/Node/Python依存導入は不要です。

```sh
make setup
make build
make init-auth
make up
make check
make down
```

`make init-auth`は4つの合成利用者（a-editor / a-viewer / b-editor / b-viewer）のpasswordをTTYの非表示入力で受け取ります。通常データ用の固定password・自動login・外部認証はありません。設定時は8〜128 Unicode文字/最大512byteで、trim/切捨てせず、salt付きArgon2idのhashだけを専用volumeへ保存します。初期化前の利用者はloginできません。

ブラウザーで **http://127.0.0.1:18003/login** を開きます。viewerは閲覧のみ。店舗を切り替えるときはlogout→別利用者でloginします。sessionは30分の絶対期限があり、logoutと再起動でも失効します。一般公開HTTPSとは異なり、local HTTPのCookieにSecure/HSTSは設定しません。

## 検査と演習

```sh
make test
make coverage
make bench
make erd-check
make sql-check
make inspect
make smoke
```

型・rustfmt・Clippy/Cargo警告・private宣言を含むRustdoc・crate/SQL境界・実compilerの違反例・実SQLite・HTTP・secret scan・ER同期を`make check`へまとめます。`make smoke`はhostの公開healthを実TCPで確認後、container内の専用一時DBで実login→注文/再送→取消し→logout→削除を確認します。通常DBを使うHTTP CRUD試験ではありません。coverage/benchmarkはローカルの計測であり、方式間の性能比較ではありません。[debugging](docs/debugging.md)、[演習](docs/exercises.md)、[実施記録](docs/exercise-log.md)、[品質](docs/quality.md)で実施/未実施を区別します。

SQLの読み方と書き方は[共通SQL規約](../../docs/SQL_STANDARDS.md)に従います。`make sql-format`は03のmigrationを整形してDDL/ERを再生成し、`make format`はこれにRustの整形も含めます。SQLFluffの整形・構文検査は`make check`とCIで実行します。既存01/02のmigrationやRust文字列内のSQLは今回の自動整形対象に含めません。

## 保持・復旧・撤収

`make down`はDBを保持します。起動中のbackup/restoreはlauncherが拒否します。

```sh
make checkpoint
make down
make backup
make restore
make rollback
make down
make destroy
```

`checkpoint`はhealth成功時の実image IDを正常版として保存します。`rollback`はそのimageを再起動し、DBは戻しません。`backup`は専用volume内のcommerce.backup.sqliteを完成後に置き換え、`restore`はschema版・integrity・FKを検証して復元します。復旧後もsessionは引き継ぎません。`destroy`は03のapp/network/SQLite volumeと生成reportだけを削除し、他教材・無関係なMySQL・共有imageのpruneは行いません。全データは破棄可能な合成データです。

書込不能の演習は、初期化済みDBに`COMMERCE_READONLY=true`、新規注文停止は`CHECKOUT_ENABLED=false`を起動時に指定します。故障フックはテスト内だけで使い、HTTP header/queryから選べません。[復旧手順](docs/debugging.md)を参照してください。

## 限界

同一process・単一writerのSQLite・店舗ごと商品100件まで。独立deploy・チーム間調整・分散transactionや本番規模性能は再現しません。Go/TypeScript教材の業務コードは共有しません。Kubernetesや別DB/認証serviceは追加していません。

[AWS図](docs/architecture.md#awsの参照配置)と[既存Terraform](../../infra/terraform/labs/03-modular-monolith/main.tf)はEC2/EBS/SSMへ対応する参照だけで、AWSの作成・配備は未承認です。screenshotsフォルダはREADME用も含めGit除外です。
