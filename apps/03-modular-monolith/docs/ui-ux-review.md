# 03 実操作とUI/UXレビュー

2026-12-17。playwright-ui-review skillに従い、ホストMCPの新規一時contextで実施した。同じagentが実装を読んでいるため、初見の利用者評価とは扱わない。[操作/AX/通信statusの証拠](ui-review-evidence.json)を参照する。Chromium 159.0.8154.107、ja-JP、Asia/Tokyo、desktop 1280×900と狭幅390×844。

## 対象と承認

通常のcommerce-data volumeを接続しないcompose.review.yamlの一時DBだけを使った。4つの合成アカウントをtest harness内で初期化し、通常のpasswordや個人profile・認証情報を使っていない。password literal入力は最初に自動承認レビューがAGENTS.mdを根拠に拒否した。その後、ユーザーが「今回の03の合成パスワードに限って承認する」と明示した例外の範囲で再実施した。一般の秘密送信や他アプリへの例外ではない。

Cookie/CSRF値、network header値、request/response body、DOM、storageは収集しなかった。公開するのは操作種別・URL・status・AX・画像digestだけで、passwordを含むtool parametersや画像本体は含めない。screenshotsフォルダのGit除外を維持する。

## タスクの結果

| 目的 | 観測 | 結果 |
|---|---|---|
| A editorとして商品を登録し見つける | 登録→検索で新商品を表示。初回は同名labelでtoolが停止。修正後はrole/nameで入力できた | 完了 |
| 商品を編集・在庫補正して注文 | 名称変更、単価500→700円、在庫3→4、数量2の注文で詳細に1400円/注文中を表示 | 完了 |
| 取消し・履歴非表示 | 取消し確認form→取消済み/version2。非表示確認後の通常一覧は既存2件だけになり、成功通知を表示 | 完了 |
| logoutして別店舗/roleで閲覧 | A logout→B viewerへ再login。Enter送信、Tabで次fieldのfocusを確認。B専用商品を表示し、更新formは出ない | 完了 |
| 誤password/未知利用者 | 両方401、同じ汎用説明。返ったpassword欄は空 | 完了 |

各captureはprovider-owned browserのterminated-owned-processを返した。正常系でpage error/request failureは観測しなかった。401は意図した拒否であり、正常応答と混同しない。実行後にreview container/networkを削除し、container内/tmpのDBも破棄した。

## 見つけて直した点

| ID | 観測事実 | 影響仮説・重要度/確信度 | 修正と再確認 |
|---|---|---|---|
| UX-01 | 登録展開後、「商品名」が検索/登録の2個に解決し、role/nameによるfillがstrict mode violationで停止 | 全体のfield移動でも目的が紛らわしい可能性。中/観測は高、利用者影響は仮説 | 検索/登録/対象商品をlabelで区別。注文・更新・補正buttonにも商品名を付け、同じ登録から注文まで再実施成功 |
| UX-02 | 登録後に27件へ増えるが、新商品が次pageに並ぶと現在pageに結果の説明がない | 保存できたかの確認に追加検索が必要。中/高 | 固定集合の成功通知をPRGで表示し、検索/pageを維持。通知は認可/保存状態に使わず、次の検索/page操作で消す。HTTPでRed→Green、MCPで作成/更新/補正/非表示の導線を再確認 |

## 残す改善候補と限界

日時のepoch表記は人が読みづらい。低優先度の表示改善候補で、アーキテクチャの整合性や認可の欠陥とは分ける。20件のcardは狭幅で縦に長いが、今回の取得範囲で文字切れ/横にはみ出す表示は観測しなかった。全scroll位置・全viewport・実機mobile・200%拡大・screen readerの包括試験は行っていない。

一時UI harnessの時計は単体試験用の注入clockであり、30分実待機のbrowser確認は行っていない。期限/失効/rotation/rateはidentityの実KDF・注入clock試験とHTTP試験で補う。agentの成功を本人の操作・理解、満足度、ASVS/アクセシビリティの全面適合の証明にしない。
