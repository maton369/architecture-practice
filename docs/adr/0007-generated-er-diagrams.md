# 0007: マイグレーション適用後のDBからER図を生成する

- 状態: accepted
- 日付: 2026-12-15
- 品質 Tier: 1

## 背景

01 MonolithではSQLite schemaを番号付きSQL migrationで管理し、`store.Open`が実行時にmigrationを適用する。ER図を手で更新するとmigrationとのずれが生じるため、migrationを唯一の正本とし、ローカルおよびCIで生成結果を検査したい。MacBook Pro M4・16GBで動作し、アプリの実行依存を増やさず、AWSや外部DBに依存しない方式が必要である。

ユーザーは2026-12-15に、ER図生成方式として `tbls` を選択し、設計案を承認した。

## 検討した選択肢

- **A: migrationから一時DBを作り、tblsでschema docsとMermaid ER図を生成する** — 長所: SQLite対応、単一バイナリ、GitHub Actionsでのschema差分検査を提供する。migrationそのものではなくDBを読むため、実アプリと同じmigration適用が必要。生成toolの版を固定・検証する必要がある。
- **B: 一時DBからSchemaCrawlerで図を生成する** — 長所: SQLiteとMermaid templateを公式にサポートする。短所: 図生成にJVM等の実行環境を加え、今回の小さなローカル教材では導入面が重い。
- **C: migration SQLを独自parserでMermaidへ変換する** — 長所: 単独の外部generator依存を避けられる。短所: SQLite SQLの構文・制約・migration順序を独自に追うparserを保守し、実行schemaと異なる解釈を生むリスクがある。
- **D: ER図を作らずmigrationと手書き図だけを維持する** — 長所: generatorやsetupを追加しない。短所: schema変更時の同期を機械的に保証できない。

## 決定

**Aを採用する。** `store.Open`を使って毎回新しい一時SQLite DBへ現在のmigrationを適用し、固定版の`tbls`でschema文書とMermaid ER図を生成する。ローカルの`make erd`は専用の生成物ディレクトリだけを更新し、`make erd-check`とCIは一時出力と追跡済み生成物を比較する。CIは差分を自動修正せず失敗させる。

## 影響

- migration実行と図生成に別のSQL parserを持たず、実行時schemaを基準にできる。
- 開発用toolが1つ増える。版を固定し、公式release checksumを検証してrepository cacheへ置く。アプリの`go.mod`・runtime image・実行時通信には追加しない。
- tblsの図がCHECK制約、部分一意index、業務トランザクションを十分表現しない場合がある。これらの意味はmigrationとarchitecture文書に残す。
- 生成物専用ディレクトリを設け、そこへ人間が直接編集しない。説明文はarchitecture文書へ置く。
- SQLite以外のDB、複数migration形式、生成速度・保守状態の変化が生じた場合に再評価する。

## 参照

- [tbls](https://github.com/k1LoW/tbls)
- [SchemaCrawler Database Diagramming](https://www.schemacrawler.com/diagramming.html)
- [設計案](../../.kiro/specs/database-er-diagram/design.md)
