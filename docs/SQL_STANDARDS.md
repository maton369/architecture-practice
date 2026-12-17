# SQLの書き方

対象はfirst-partyのSQLファイルと、Go/TypeScript/Rust等へ埋め込むSQL。機械的な整形は[SQLFluff設定](../.sqlfluff)を正とする。業務上の判断は要件・設計・ERと照合する。

## 読む順序が分かる配置

- ファイル冒頭に、日本語で役割、適用元、所有module、他moduleとの境界を書く。SQL構文そのものの解説は書かない。
- テーブルごとに空行を挟み、直前のコメントで何を保存するかを説明する。列は識別/所属 → 業務値 → 状態/競合制御/日時 → テーブル制約の順を目安に、関連するものを近づける。
- 一つの列・テーブル制約は一つのまとまりにし、長いCHECK/FKは括弧内で改行する。列の定義と複合制約の間は空行を置く。
- コメントは「なぜ」と契約を書く。NULLの意味、金額の単位、snapshotと現在値の違い、削除後も残す識別子、複合FKにtenantを含める理由等を対象とする。名前で明白な列へ定型説明を繰り返さない。

## 整形と命名

- インデントは4スペース、1行100文字を上限とする。無意味な桁揃えはせず、長い式を分ける。
- SQL keyword・型・NULL/TRUE/FALSEは大文字、識別子・組込み関数は小文字。識別子はsnake_case。文字列はsingle quote、identifierのquoteは予約語等で必要な場合だけ。
- カンマは前項目の末尾へ置き、その後に空白を入れる。演算子の前後に空白を置く。SQL文はsemicolonで終え、ファイル末尾に改行を置く。
- SELECTの列、JOIN、WHERE、GROUP BY、ORDER BY等を行で分ける。複数の述語はAND/ORとともに改行し、論理のまとまりを括弧で示す。更新対象の列も一つずつ追える形にする。
- 取得列は列挙する。複数テーブルでは列を修飾し、aliasは短さより意味を優先する。COUNT(*)をSELECT *禁止と混同しない。

## 制約と変更の扱い

- 業務の不変条件をNOT NULL・CHECK・UNIQUE・FKへ表し、複数列の条件はtable constraintへまとめる。既存DDLの整形時に制約・列順・default・型・NULL許可を変えない。
- tenant所有の主キー/一意性/関連がtenantを含むかを確認する。書式が揃ってもテナント認可や業務整合性が証明されたとは扱わない。
- 値にはdriverのplaceholderを使う。動的な列名/sort等は固定allowlistから選ぶ。具体的な強制と限界は[共通規約](CODING_STANDARDS.md)と各アプリの境界検査に従う。
- 適用済みmigrationは原則追記で発展させ、schemaを変えるなら次の版を作る。特にdigest/checksumを保存するmigrationはコメント・空白も変更しない。formatコマンドは実行前に対象を確認する。
- 今回の03は版番号だけを確認する学習用の初期DDLで、整形と説明だけを変更する。実SQLiteのschema metadataを変更前後で比較し、既存DBを作り直したりuser_versionを進めたりしない。02のdigest付きSQLは対象外。

03の例は[0001_commerce.sql](../apps/03-modular-monolith/crates/db/migrations/0001_commerce.sql)。password_hashのNULL、商品/注文snapshot、取消し後の冪等キー保持等の理由を使用箇所で読めるようにする。

## DockerとCIでの強制

```sh
make -C apps/03-modular-monolith sql-check
make -C apps/03-modular-monolith sql-format
make -C apps/03-modular-monolith check
```

SQLFluff 4.6.1と間接依存を[requirements](../tools/sql/requirements.txt)へ固定し、03のDocker開発imageへ導入する。ホストへpip packageを導入しない。dialect=sqlite、templater=raw、layout/capitalisation群、100文字、inlineのnoqa無効を設定する。parse失敗はそのまま失敗とし、ignoreやforceで通さない。SQLFluffの対応範囲は[公式SQLite方言](https://docs.sqlfluff.com/en/stable/reference/dialects/sqlite.html)と[設定](https://docs.sqlfluff.com/en/stable/configuration/)を参照（確認2026-12-17）。

現在の自動検査対象は03のmigrationと生成DDL。`make check`経由で既存CIにも接続する。03の[拒否試験](../apps/03-modular-monolith/scripts/test_sql_style.py)では整形違反・構文不備・noqaによる抑制を実toolで検査する。生成DDLは直接編集せず、migrationから`make erd`または`sql-format`で再生成する。

01/02の既存migrationとアプリ言語内のSQL文字列には、このSQLFluff検査を接続していない。後続教材では初回から採用し、別のDBを選ぶ場合は方言を明示する。既存のSQL配置/placeholder検査は維持する。snake_caseの意味、列の並び、コメントの正しさ、認可、indexの有効性、実行計画、migrationの安全性はレビューと実DB試験で確認する。SQLFluff成功をそれらの合格や本人の理解と呼ばない。
