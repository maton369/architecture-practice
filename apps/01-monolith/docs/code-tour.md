# Code Tour: 貸出を入口から保存まで追う

初めに `make up` し、利用者Aで本1を借ります。[main](../cmd/library/main.go)から読むか、以下の順に実際の関数を辿ってください。ファイル内はシンボル名で検索できます。

| 順 | ファイル・関数 | 呼出元 → 役割 → 呼出先 | 入出力・境界 |
| --- | --- | --- | --- |
| 1 | `cmd/library/main.go#run` / serve | CLI → Store/Newを組立て → HTTP Server | 起動時migration、timeout、SIGTERMでgraceful shutdown。containerはこのバイナリ1つ |
| 2 | `internal/web/app.go#ServeHTTP` | HTTP → Host・ヘッダー・rate・session・CSRF → mux | loopbackのHost、POST本文8KiB、各requestにID。identityはbodyのmember_idから決めない |
| 3 | `internal/web/app.go#borrow` | mux → book IDを検証 → library.BorrowBook | book ID＋サーバー側Actor。成功は303で貸出詳細へ |
| 4 | `internal/library/service.go#BorrowBook` | web → 権限・ID検証、ID/UTC時刻、Tx → Store.InsertLoan | Tx開始、commitまたはrollbackをここで所有 |
| 5 | `internal/store/store.go#InsertLoan` | library → 蔵書存在確認とparameter化INSERT → SQLite | 部分一意indexとON CONFLICTで二重貸出を拒否。別接続・別processでもDB制約が最後に守る |
| 6 | `internal/store/store.go#Loan` | library → id AND member_idで取得 → DTO | 他人の貸出は取得後に隠すのではなくSQLで0件。member_idを応答へ返さない |
| 7 | `internal/web/app.go#detail` / render | 詳細GET → 所有者scope → html/template | 保存済みtitleもescapeし、JST表示。session cookieやCSRFをログへ出さない |

返却は `internal/web/app.go#returnBook` → `internal/library/service.go#ReturnBook` → `internal/store/store.go#ReturnLoan`。SQLの `COALESCE(returned_at, ?)` により最初の返却日時を維持します。古い貸出の返却再送で、新しく同じ本を借りた別利用者の貸出を解除しません。

`ReturnBook`は貸出ID・利用者ID・返却日時をstoreの`ReturnRequest`へまとめて渡します。Txの所有者はlibraryのままです。HTTP入口の`ServeHTTP`は`setSecurityHeaders`、`isLoopbackHost`、`serveHealth`、`serveStylesheet`へ下位処理を委ねます。snapshot復元は`RestoreSnapshot` → `validateSnapshot` → `replaceFromSnapshot`の順で、検証を通過したファイルだけを置換します。

schemaとseedは `internal/store/migrations/0001_library.sql`。有効貸出だけのbook_id一意indexと、book_idのFKを探してください。初回migrationだけseedし、再起動で履歴を消しません。

## モノリスのどこを見るか

web・library・storeは別ファイルでも同じGoバイナリです。関数呼出しにネットワークはありません。SQLiteの同一Txを使え、全部一緒にbuild・停止します。`go list`のimportを用いた検査が逆向き依存を拒否します。この教材ではserviceが具体Storeに依存し、クリーンアーキテクチャのrepository interfaceや別サービスを増やしていません。

## 蔵書CRUDを追う

| 操作 | 呼出元 → 業務 → 保存・取得 | 契約と変更箇所 |
| --- | --- | --- |
| 登録 | `internal/web/books.go#createBook` → `internal/library/books.go#CreateBook` → `internal/store/books.go#InsertBook` | BookInputのtitle/authorのみ。libraryで権限・空白・Unicode文字数を検証しTx開始。採番後commit、303で詳細へ |
| 参照 | `internal/web/books.go#bookDetail` → `internal/library/books.go#Book` → `internal/store/books.go#Book` | 蔵書は公開。貸出へのリンクMyLoanIDだけはSQLのmember_idで自分に限定。templateのbookが表示/編集フォームを描画 |
| 更新 | `internal/web/books.go#updateBook` → `internal/library/books.go#UpdateBook` → `internal/store/books.go#UpdateBook` | URLのIDとBookInputをBookUpdateへまとめる。title/authorだけをUPDATEし、貸出・IDを触らない。編集競合は後勝ち |
| 削除 | `internal/web/books.go#deleteBook` → `internal/library/books.go#DeleteBook` → `internal/store/books.go#DeleteBook` | webで明示確認、libraryで権限とTx、storeでNOT EXISTS(loans)付きDELETE。履歴あり409、不存在404、成功303で一覧へ |

表示フォームの有無だけで権限を決めません。`chooseMember`がserver sessionへCanManageBooksを設定し、各library書込が`requireCataloguer`で再検査します。CRUDは共有蔵書の管理、貸出の参照・返却は個人所有であり、後者のWHERE条件を外してはいけません。

貸出履歴がある本を削除できない理由は[ADR 0002](adr/0002-book-crud.md)。削除方針を変えるならSQLだけでなく、library、HTTP拒否試験、snapshot/復元への影響を先に調べてください。現在の追加機能は既存schemaのまま動きます。

## 最初に変更する箇所

## ER図をmigrationから追う

`make erd` / `make erd-check` → `cmd/schema-docs/main.go#run` → `generateDocumentation` → `store.Open`の順で一時DBへmigrationを適用し、`runTblsCommand`が固定版tblsへschemaだけを渡します。実行中アプリのDBやvolumeは読みません。

更新modeは生成が完了してから`replaceDirectory`でdocs/schemaだけを置き換え、検査modeは`compareDirectories`がfile名とbyteを照合して差分時に失敗します。一時DB・出力は成功/失敗の両方でcleanupします。ER図から読めない制約はmigrationと[architecture](architecture.md)を確認し、生成物を直接編集しないでください。

## 業務ルールを変更する箇所

業務ルールはlibrary、SQL制約・保存はstore、応答やフォームはweb。貸出上限の変更演習は[exercises.md](exercises.md)から始めてください。HTTP handlerだけへルールを書き足すと、直接serviceを呼ぶテストで守れなくなる点を確認します。
