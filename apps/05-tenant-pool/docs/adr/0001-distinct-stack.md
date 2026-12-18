# ADR 0001: 先行教材と異なる言語・FW・DBでPoolを学ぶ

- 状態: proposed（2026-12-18、候補を選定。実装前のDocker技術検証は未実施）
- 判断者: ユーザーの段階判断委任に従うagent。本人の技術選択/理解の確認を意味しない。

## 背景

05はPool・実DB RLS・tenant識別/認可・接続再利用を学ぶプロジェクト管理。ユーザーが05以前のstackとの非重複を指定した。01 Go/標準HTTP/SQLite、02 TypeScript/Node/Hono/SQLite、03 Rust/Axum/rusqlite/SQLite、04 Python/FastAPI/Psycopg/Jinja2/PostgreSQL/Caddyを新backendの選択肢から除く。

Docker/Composeは必須のため再利用し、HTML/CSSと共通検査も継承する。「非重複」は業務backendの言語/FW/driver/DB製品に適用する。共通のHTTP/TCPやRLSの概念まで別物にする解釈は採らない。Go/PostgreSQLという旧計画は新指示により置換する。

## 検討した選択肢

| 層 | 候補 | 判断 |
| --- | --- | --- |
| backend | C#/.NET 10 LTS＋ASP.NET Core Razor Pages | 採用候補。型付きの業務とページ単位のSSR、組込みの認証/認可/CSRF経路を学べる。SDK/言語の学習負荷は増える |
| backend | Java/Spring Boot＋Thymeleaf/JDBC | 新しいstackで実現可能。今回はRazor Pagesへ寄せて小画面を作る。Javaを不適切とは判断しない |
| DB | CockroachDB single-node | 採用候補。共有tableの実RLSを残し、04とは別のDB engineを使う。分散DBのHA/性能を今回の目的にしない |
| DB | SQL Server | RLSの候補だが、現行公式資料はx86-64 containerのみをsupportし、Rosetta/QEMU等のemulationは未support。M4の既定案から外す |
| DB | YugabyteDB | 実RLSの選択肢。PostgreSQL由来のYSQLと追加processの理解が必要になり、今回は候補比較へ留める |
| DB | SQLite/PostgreSQL/MySQL等のアプリ認可だけ | 前2つは重複。他製品でRLSをアプリfilterだけへ置換すると05の必須演習を失うため採らない |
| view/driver | Razor Pages＋Npgsqlのparameter化SQL | 採用候補。別のSPA/TypeScript、ORM、proxyを足さずSQLとTxを読む。EF Coreも候補だがRLS設定の経路を隠さない方を優先 |

stack-selectionのbackend/dataにある採用条件も比較し、利用率ランキングを選定根拠にしない。C#の意味はWindows/Azure専用ということではなく、Docker/Linuxで動かす計画とする。

## 決定

**C#/.NET 10 LTS＋ASP.NET Core Razor Pages＋Npgsql＋CockroachDB single-node**を次工程の検証対象にする。Kestrelをlocalhost18005へ公開し、DBは内部network。app1＋DB1、業務2画面＋login、キュー/キャッシュ/proxyなし。runtime上限の仮予算は約2.5GiB、開発toolは別1.5GiB。同時起動は05だけ。まだ実測値ではない。

CockroachDBはPostgreSQL wire protocolに互換があるが、PostgreSQL serverとは別製品。SQL/driver互換を完全な挙動互換と扱わない。single-nodeの開発用例外によりlicense key不要という公式条件を確認したが、商用/複数nodeへ流用しない。外部telemetry/自動更新等の停止条件も採用版で確認し、実行時は外部通信を持たないnetworkにする。

## 実装前の確認条件

1. 使用版・Docker manifest digest・ARM64対応を固定し、M4で実起動とメモリを測る。ARM64 Linux binaryの存在だけでDocker manifestの対応まで確認済みにしない。
2. 非owner/non-admin/NOBYPASSRLSでENABLE/FORCE RLS、USING/WITH CHECKを実行。意図的なtenant WHERE欠落でも他社read/writeを拒否し、FK/unique/TRUNCATE/backup等の別境界を確認する。
3. membershipから作ったTenantContextだけをTxのtenant設定へ渡す。設定なし/不正値はdefault tenantへ落とさず拒否する。公式のapplication_name例とcustom settingの資料差を採用版で確かめる。
4. 接続pool最大1でA→B→設定なしを試し、commit/rollback/cancel/例外後も漏れない。tenant別connection stringで偶然別poolにする代用は不可。アプリ認可も維持する。
5. serializable retryを採用版で検証し、上限付きでTx全体だけ再試行する。外部副作用は入れない。PGのpg_dump/advisory lockをそのまま移す計画にしない。
6. XML documentationの日本語コメント、nullable、Roslyn analyzer、warnings-as-errors、formatter、SQL/依存境界、実compilerの拒否fixtureを規約/検査へ落とす。コード実装前にL1ゲートを通す。

上を満たせなければ候補を再選定し、RLSや非重複条件を黙って緩めない。このADRだけで「動作確認済み」へ進めない。SDK/package/imageの版はPoCの段階で確定する。

## 影響

事業の仮説と技術の新規性は分ける。Poolの学習は言語の新規性ではなく、共有資源と行分離・認可・接続contextの経路で評価する。分散DBをsingle-nodeで使うためHA/複数AZ/noisy neighborの実規模は再現しない。AWSはEC2 app＋DB＋EBSという既存の参照配置へ対応させる計画で、配備/料金実測はしない。

既存Terraformのnode ID `postgres`とport5432は旧計画の論理名/接続契約。製品をinstallするTerraformではない。採用確定時に図とnode名/SQL port/移植手順を同期し、04の資源や05以外の教材は変更しない。

## 参考資料

2026-12-18に公開本文を確認。stableの説明は更新されるため採用版で再確認する。

- [Razor Pages](https://learn.microsoft.com/en-us/aspnet/core/razor-pages/?view=aspnetcore-10.0)、[.NET support](https://learn.microsoft.com/en-us/dotnet/core/releases-and-support)：ページ単位SSRとLTSの選択。
- [CockroachDB RLS](https://docs.cockroachlabs.com/docs/stable/row-level-security)：policy/権限/制約による迂回範囲。認証の代替ではない。
- [single-node license](https://docs.cockroachlabs.com/docs/stable/licensing-faqs)、[Dockerのローカル手順](https://docs.cockroachlabs.com/docs/stable/start-a-local-cluster-in-docker)：開発用途の条件。クラウド登録やlicense取得はしていない。
- [Npgsql](https://www.npgsql.org/doc/basic-usage.html)、[pool設定](https://www.npgsql.org/doc/connection-string-parameters)：接続返却/parameter/pool。正確なCockroachDB互換性は未実測。
- [SQL Server containers](https://learn.microsoft.com/en-us/sql/linux/sql-server-linux-docker-container-deployment?view=sql-server-ver15)：現行のCPU/emulation制約を確認。
- [YugabyteDB policy](https://docs.yugabyte.com/stable/api/ysql/the-sql-language/statements/dcl_create_policy/)：RLS候補として比較。
