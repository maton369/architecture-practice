# 障害の調べ方

最初に`make status`とCompose logsを見る。ログはrequest_id・tenant_id・method・status・levelだけで、氏名やSQL例外は含まない。同じ要求を[Code Tour](code-tour.md)の順で追う。コマンドはapps/02-layeredで実行する。

| 症状 | 確かめる場所・手順 |
|---|---|
| 401 | 再起動/期限でsessionが失効する。画面の合成利用者を選択し直す |
| fixture切替403 | 利用者と会社の組合せ。a-editor/a-viewerはA、b-editor/b-viewerはBだけ |
| POSTだけ403 | 古いCSRF、別Origin、viewer。127.0.0.1:18002の画面を読み直す。tokenをログへ出して調べない |
| 不存在/越境404 | contextとSQLのtenant条件。B専用ID=900をAで読む演習では正常な拒否 |
| 409 | hidden versionと現在のversion、退職状態、archive、社員番号一意。古い画面の値を新versionへ黙って差し替えず再確認 |
| 400/413/415 | 入力schema、Unicode文字数、制御文字/UTF-8、重複key、8KiB、formのContent-Type |
| 429 | session内の1分上限または上限128session。待つか期限後に再選択。再起動でリセットされる単一processの簡易制御 |
| 503 | DB read-only、schema不一致、接続障害。`make inspect`と保存先/環境設定を確認。内部messageを応答へ露出する変更で調べない |
| 別教材を停止するよう求められる | 共通launcherの排他。対象を確認して手で停止する。無関係なcontainerを一括削除しない |

## 故障・回復

正常な`make up`→`make smoke`→`make checkpoint`の後、`DIRECTORY_READONLY=true make up`でvolumeと接続をread-onlyへ変える。`make smoke`はreadが200・書込が503になることを確認する。環境変数をfalseへ戻した通常の`make up`または`make rollback`で復旧し、もう一度smokeを通す。

checkpointは稼働containerの実image IDを保存する。buildだけでlatestが別imageへ動いても、latestを正常確認済みの代わりにしない。実imageをDockerが参照できない場合は失敗し、既存baselineと稼働appを保持する。正常な最新ソースをbuild・起動・smoke確認してからcheckpointを作り直す。rollbackは復旧imageの準備を先に行うため、baseline欠落では現在のappを停止しない。

rollbackは正常imageの再指定でありDBの巻戻しではない。データの復旧は`make down`→`make restore`→`make up`。snapshotが壊れている/別schema/symlinkなら元DBを保持して拒否する。起動中のDBファイルを単純copyしたり、稼働中にrestoreを強行したりしない。

build/型/lintのエラーはDocker内の`make check`で再現する。ルールや型を弱めず該当する層を直す。source mapとNode debuggerを人が使う場合もポートをlocalhostに限定する。browserの実操作は最新AGENTS.mdと[UI/UXレビュー](ui-ux-review.md)に従い、一時contextと合成DBを使う。

## container内は正常なのに画面が開かない

`docker compose ps`のPORTSと`curl --fail --max-time 5 http://127.0.0.1:18002/health`を確認する。Engine 29.9.2ではinternal-onlyの接続でPortBindingsの要求が残っても実公開portが空になった。02は専用の通常bridgeと127.0.0.1への公開を使う。`make down`→`make up`でnetworkを作り直し、DBは保持する。`make smoke`はhost側のこの疎通に成功してからcontainer内のCRUDへ進む。外向きnetwork遮断の保証は行わない。
