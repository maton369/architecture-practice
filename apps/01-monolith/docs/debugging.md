# AIなしの調査と復旧

## 最初に見るもの

アプリのディレクトリで `make status`、`make inspect`。前者はcontainer/health、後者はDBのbooks/active_loansです。Dockerの詳細ログは次で読めます。

```sh
docker compose -p arch-01-monolith logs --tail 30 app
```

正常起動はJSONログの `library listening`。HTTP内部失敗は `request failed` とレスポンスのX-Request-IDで照合します。cookie・CSRF・合成利用者の操作内容はログへコピーしません。業務上の409/404をサーバー故障と混同しないでください。

| 症状 | 先に立てる仮説 | 確認と対処 |
| --- | --- | --- |
| Dockerへ接続できない | daemon停止／現在contextが違う | Docker Engineを起動。launcherは接続失敗を無視して起動しない |
| 起動が拒否される | 他教材または同時起動command | 表示された教材をその教材のmake downで止める。ロック中ならcommand終了を待つ。lock fileを削除して回避しない |
| 401 | fixture session未選択／再起動で失効 | 画面で利用者を選ぶ。DBの貸出は保持される |
| 403 | CSRFが古い、見学者、別Origin/Host | 再読込して合成利用者を選び直す。CSRF検証を無効化しない |
| 404 | 別利用者または存在しない貸出 | A/Bの別cookie jarで確認。GET/返却のSQL両方にmember_id条件があるかを見る |
| 409 | 同じ本が既に貸出中 | 一覧を更新。部分一意indexを外して回避しない |
| 蔵書削除で409 | 貸出中または返却済みの履歴が存在 | storeのDeleteBookとNOT EXISTS条件を読む。返却しても削除可能にはならない。CRUD練習用に履歴のない本を登録する |
| 蔵書保存で400 | 空・Unicode文字数超過・制御文字・不正ID、削除確認なし | libraryのnormalizedBook/validBookField、webのbookID/deleteBookを確認。titleは200文字、authorは100文字 |
| ソースを変えても画面が古い | 起動中のimageを使い続けている | make down後にmake upして再buildする。DBは保持される。稼働中のmake upだけでは再buildしない |
| 413/429 | 入力8KiB/300要求毎分を超えた | 入力を減らす／待つ。テストの新app instanceは独立したrate状態を持つ |
| 500/health不良 | DBアクセス、disk、起動失敗 | request_idとログ、volume mount/空き容量を確認。DBファイルを手で編集して復旧しない |

## 本当に同時要求を扱っているか

`make test` のConcurrentBorrowとIndependentConnectionsを探します。前者は10要求、後者は同じ実DBへ独立した2接続を作り、成功が1件だけかを確認します。SQLiteのimmediate Tx、busy timeout、部分一意indexを合わせて読むと、GoのMutexだけで整合性を装っていないことを確認できます。

蔵書削除との競合は`TestDeleteAndBorrowOnIndependentConnectionsCannotBothSucceed`。片方が削除に成功すれば貸出は404、貸出に成功すれば削除は409となることを同じDBの別接続で確認します。historyのFKや削除条件を外して対処しないでください。

## 故障の再現

最小は `make down` 後にhealth URLが接続失敗になること。DBアクセス失敗はHTTPテストのDatabaseFailureでDBを閉じ、UIにSQL内部情報が出ず500になることを検査しています。実行中volumeの権限を手作業で変える必要はありません。

## 正常状態への復旧

READMEのcheckpoint/rollbackを使います。データは保持されます。schema変更はimageだけで戻せないため、停止してbackup/restoreを組み合わせます。RestoreRejectsのテストは、SQLiteとして正常でも別用途のDBなら既存の図書館を置き換えないことを検証しています。

HTTPを使うsmokeはブラウザーの代替描画試験ではありません。画面配置・キーボード操作・スクリーンショットは手動確認の対象です。エージェントによるbrowser自動操作には使い捨てVMが必要です。
