# ADR 0005: Rustのcrate境界と借用したTransactionを使う

- 状態: accepted
- 日付: 2026-12-17

## 背景

Go設計・実装順序の承認後、ユーザーが「03のバックエンドはGo以外」、比較候補から「Rust＋Axum＋rusqlite」を選択した。商品・在庫・注文、ローカルログイン、同一DB Tx、Docker、100商品上限は引き継ぐ。ADR 0001〜0003のGo固有部分を置き換える。認証・整合性の要求自体は変更しない。

## 検討した選択肢

- TypeScript＋Node＋Hono＋SQLite: 02の知識を使い境界の差へ集中できる。非公開範囲と寿命には追加の静的/実行時検査が必要。
- Rust＋Axum＋rusqlite: 別言語として所有権、crate privacy、借用の寿命も学べる。コンパイル時間と学習負担が増す。ユーザー選択。
- SQLite接続をasync SQL clientへ変える: 非同期I/Oの組立ては容易だが今回の同期・同一Txを借用する公開APIに不要な複雑さを加える。

## 決定

Rust 1.100.1、edition 2024、Axum 0.8.9、rusqlite 0.44.0を固定し、Cargo.lockを保存する。catalog/inventory/ordersを別crate、内部storeをprivate moduleとする。identity/core/db/application/web、開発専用codecheckもworkspace内の独立crateとする。分割は単一binaryのコンパイル境界であり、コンテナや配備単位を増やさない。

applicationのprivate uowだけがTransactionを開始・commitする。公開ApiはTransactionとActorを借用し、任意SQL実行口やConnection accessorを公開しない。Scopeをcallbackの寿命に結び付け、外へ持ち出す例とprivate store importが実コンパイラーで失敗することを試す。crate間の禁止依存・SQL所有権・private宣言のRustdocは開発用AST検査で補う。missing_docsだけでprivate宣言の説明を検査したとは扱わない。

同期rusqliteとArgon2idはTokioの上限付きspawn_blockingで処理し、async workerを塞がない。開始済みspawn_blockingはtimeoutだけでは中断できないため、短いbusy_timeout、有限の入力・KDF cost・同時実行数で占有を制限する。Txとlock guardはawaitを跨がない。HTMLは自動escapeするtemplateを採用し、採用版と検査は実装時に固定する。

Rustdoc・named table cases・共通fixture・doctest、安定版で動くbenchmarkとcoverageを用意する。Goのrace detector/TestMain/t.Helperを実施したことにはしない。Docker内rustfmt、Clippy全target（警告0）、nextestと別途doctestを実行する。

## 影響

Go試作の未公開source/modを撤去し、Docker/Make/Compose・steering/spec・規約・CIをRustへ揃える。開発検査のメモリ上限は1GiBの当初案から1536MiBへ変更し、build jobs=1とする。稼働768MiBは維持する。01/02のソースや04以降のstackは変更しない。AWSの単一app/EC2/EBS配置と既存Terraformは変えず、資源の作成・配備を行わない。Rustのprivacy/借用は認可や業務整合性の代替ではなく、実DB/HTTPの拒否試験を残す。

## 参考資料

- [Rust module privacy](https://doc.rust-lang.org/book/ch07-03-paths-for-referring-to-an-item-in-the-module-tree.html)
- [rusqlite Transaction](https://docs.rs/rusqlite/0.44.0/rusqlite/struct.Transaction.html): Drop時rollback、commit、借用とSend/Syncの制約。
- [Axum](https://docs.rs/axum/0.8.9/axum/)
- [Tokio spawn_blocking](https://docs.rs/tokio/latest/tokio/task/fn.spawn_blocking.html)
- [RustCrypto Argon2](https://docs.rs/argon2/latest/argon2/)

資料確認: 2026-12-17。サービスのRust採用例と、この教材の構成を同一視しない。

03のmembershipは1利用者1店舗をDBのusername PK/FKで表し、多所属を選択するUIを増やさない。tenantを含む業務tableの複合key/FKは維持する。4つの合成accountをlogout/reloginで切り替える承認済み要件に対応する。
