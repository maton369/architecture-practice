# 02の実操作とUI/UXレビュー

2026-12-16。Playwrightを使う既存REA MCPで、実ブラウザーの表示とフォーム操作を確認した。userの指示で隔離VM必須条件を廃止した後、ホストの既存browserを新しい一時contextで起動した。個人profile・資格情報へは接続していない。

## 調べた前例と採用した方法

| 前例 | 採用した点 |
|---|---|
| [Playwright Test Agents](https://playwright.dev/docs/test-agents) | 画面探索を先に行い、発見を計画・再現テストへ落とす。テストをskipした結果を成功にしない |
| [Vercel dogfood](https://github.com/vercel-labs/agent-browser/blob/main/skill-data/dogfood/SKILL.md) | 主要な画面とエラー状態を実操作し、指摘ごとに再現手順と画像を残す。CLI導入やauth state保存の指示は採用しない |
| [UXAgent](https://arxiv.org/abs/2504.09407) / [NN/g](https://www.nngroup.com/articles/synthetic-users/) | agentの観察を改善仮説づくりに使い、実ユーザーの満足度や行動の実測と混同しない |

手順はclaude-skillsのplaywright-ui-reviewへ反映した。AGENTS.mdには曖昧な見た目の基準やUI/UX合格点を追加していない。実装を既に知るagentによる評価であり、独立した初見利用者のテストではない。

## 実行条件と証拠

- origin: localhostの専用port18012。通常の18002のDBとは接続しない。
- app: 02のruntime imageを使う一時container。DBは専用tmpfsで合成seedから作り、終了後にcontainerごと破棄した。
- browser: MCPが所有するlaunch、新しいstorage/context、終了時はterminated-owned-process。MCP報告版はChromium 159.0.8154.107。ツールはbrowser hostのOS/architectureを直接観測していない。
- viewport: desktop1280×900、狭幅390×844。ja-JP、Asia/Tokyo、service worker block。
- 画面のrole・label・文言を使ってclick/fill/pressした。APIの直接POST、Originの注入、force click、DOMの改変でタスクを通していない。
- networkのheader値・request/response body・cookie/storageは保存していない。[証拠要約](ui-review-evidence.json)はstep ID、結果、status、対象URL、MCPのevidence IDのみ。ツールの操作完了とUIの目的達成は別に判定した。
- 2026-12-16のユーザー追加指示で、各プロジェクトのscreenshotsフォルダは掲載用途にかかわらず全体を.gitignoreで除外する。画像はローカルだけに保持し、本書やREADMEには埋め込まない。公開する操作記録・AX・画像のdigestと、画像ファイルの公開範囲は区別する。

初回レビューの8回のcaptureで、保持された通信は対象originだけ、page errorとrequest failureは0、event欠落は0。初回401・重複409は期待した拒否で、利用者切替の403は不具合として区別した。consoleにはfavicon404もあり、業務の阻害と分けた。これは保持された観測範囲であり、全browser background通信をnetworkレベルで遮断した証明ではない。

## 実行した目的

| タスク | UIから確かめた結果 |
|---|---|
| 初回に会社Aの更新担当を選び名簿を開く | 修正前は「切り替える」で403となり完了不能。修正後は同じ操作で名簿を表示 |
| 新しい社員を登録する | UI001・合成氏名・部署を入力し、「登録する」から詳細画面の在籍v1と入力値を確認 |
| 登録した社員を探して部署を変更し退職させる | 検索→氏名リンク→部署を研究へ変更→保存→退職。詳細画面の研究・退職v3を確認 |
| 重複社員番号からの復帰を観察する | 同番号で登録すると409と説明を表示。入力formがない別画面へ移り、画面内の戻り先は一覧のみ |
| 狭幅で検索しEnterで送信する | 390pxで氏名を入力しEnterで検索。結果1件と対象行をAX/画面で確認 |

## 発見と対応

### UI-01: 利用者切替が実フォームでは403になる（高・修正済み）

再現: 初回画面→会社Aの更新担当/会社A→「切り替える」。成功条件は名簿の表示だが、修正前は「許可しない送信元です」で止まった。HTTP helperはOriginを明示設定していたため実formとの差を見落としていた。

原因判断: Referrer-Policyがno-referrerで、通常のHTML form送信ではOriginがnullになりうる。[MDNの説明](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy#effect_on_the_origin_header)と照合し、同一originのformを妨げないsame-originへ変更した。Originの実値は収集しておらず、コード・仕様と、1項目変更後に同じ画面操作が成功した結果から判断した。

Origin/CSRFの検査は維持し、null Originを新たに許可していない。[HTTP回帰試験](../tests/http.test.ts)で設定とnull拒否をRed→Greenで確認し、MCPで一覧・登録・保存まで再確認した。

修正前の403と修正後の一覧表示は、上記の再現手順と証拠要約に記録する。

### UI-02: 初回を操作ミスのように見せる（中・改善済み）

観測: 初回から401と「操作を確認してください」が大きく表示され、利用者を選ぶ説明はその下にある。利用者未選択は想定した開始状態である。

仮説と案: 故障と受け取る可能性があるため、初回だけ「学習用の利用者を選んで開始」の専用案内へ変える。HTTPの401という認証境界の契約と、見出し/案内の改善を分けて検討する。後続実装で専用案内へ変更し、社員データを隠した401を維持した。実ユーザーの受け取り方は未検証。

### UI-03: 重複エラーからformへ戻る案内がない（中・改善済み）

観測: 重複番号の409画面には社員番号の説明と一覧リンクだけがあり、氏名・部署の入力欄やformへ戻るcontrolがない。ブラウザーの戻るで入力が復元するかは未確認なので、「必ず入力を失う」とは断定しない。

案: 同じformで許可項目だけを安全に保持し、番号欄へ説明を出すか、修正へ戻る導線を追加する。再送・version・CSRFの契約を維持した別の変更として扱う。

### UI-04: 狭幅の表で右側の操作への手がかりが弱い（低〜中・改善済み）

観測: 390pxでは表の右側の版・操作列が最初のviewportに表示されない。画面の残りや横スクロールの全経路を検証したわけではなく、「操作不能」とは断定しない。

案: 横スクロールの案内、主要操作の固定、技術的な版の優先順位を検討する。desktop中心の教材という目的に照らし、全面的なモバイルUI刷新までは求めない。

## 後続実装と共通機能の再確認（2026-12-16）

UI-02は401を維持した開始案内へ変更した。UI-03は新規登録の既知400/409だけを同じformへ返し、schemaで有効な社員番号・氏名・部署だけをescapeして保持する。未知キー/不正値は戻さず、認可・CSRF・再送時の一意検査を維持する。更新のversion競合は自動再適用しない。UI-04は表の横スクロール案内・focus可能な領域・説明との関連を追加した。viewerの一覧リンクは「詳細を見る」とし、編集を案内しない。

[追加HTTP試験](../tests/form-recovery.test.ts)は修正前4失敗→修正後4成功。型・lint/TSDocも成功した。その後、同じtmpfs DB方式で8回の追加captureを行った。[追加証拠](ui-review-followup-evidence.json)にstepごとのAX・URL/status・browser cleanupを残す。実装を知るagentの再検証であり、初見の利用者評価ではない。native selectの選択は画面ラベルを確認した上で既知option valueをMCPへ渡した。キーボードEndでは並び順が変わらなかったため、その実行をsort成功に数えず、select_optionで選択表示・URL・行順を再確認した。

| 目的 | 追加captureと実際に確認した結果 |
|---|---|
| 開始 | ui2_welcome: 401のまま開始案内、社員データなし |
| CRUDと状態 | ui2_crud: 番号重複409で入力保持→番号だけ修正→登録v1→部署変更v2→退職v3→削除v4→復元v5（退職）→復職v6 |
| 検索/絞込/空 | ui2_paging: 氏名部分一致＋部署完全一致で1件、条件リセット。空結果はHTTP試験で確認し実UIは未確認 |
| 並び替え/ページ | ui2_sort: 部署・氏名順、3件表示、次/前ページの行が変わる。部署同値は氏名順、同名のID tie-breakはrepository試験で確認 |
| 状態filter | ui2_state_filters: 削除後の通常一覧は24件、退職＋削除中だけで当該1件、復元後は退職v9 |
| 権限/会社 | ui2_roles: A閲覧者の詳細に保存/状態操作なし、所属しない組合せ403、Bは2件だけ。同じ/employees/1がA001とB001で異なる。ログアウトで開始案内 |
| 狭幅/keyboard | ui2_mobile: 390px、Enter検索、横スクロール領域でArrowRight、Tabで行リンクへfocus。注記・移動・focus枠を画像で確認 |
| エラー表示 | ui2_duplicate_preview: 重複説明と修正可能formの実画像 |

追加8captureの保持された観測でpage error/request failure/event欠落は0、対象は18012のみ。401・所属不一致403・番号重複409を想定した拒否と区別した。favicon404は残るが業務の阻害は観測していない。ツールのactions_completedは操作が実行された意味であり、目的達成は上表とAXを別に照合している。

改善後の登録form・狭幅の一覧・初回案内・focusの確認結果は上表と追加証拠に記録する。

## 未確認と判定範囲

browser操作に通常DBは使わず、一時app/DBは確認後に停止・破棄した。既存のHTTP/実SQLite試験は直接の不正要求、CSRF、cross-tenant read/write、副作用不変、version競合、保存障害を扱う。UIで書込buttonがないことだけを認可の証明にしない。

全Tab/Shift+Tab経路、200%拡大、screen reader、axe、他browser/実機、日本語IME、browser Back、2tab競合の実UIは未確認。viewerの詳細見出しには「編集」が残るため、読取専用と明記する文言を今後改善できる（操作制御は確認済み）。本人の操作・理解・AIなし変更は未確認。技術検証の最新結果は[品質記録](quality.md)と[演習記録](exercise-log.md)を正とする。
