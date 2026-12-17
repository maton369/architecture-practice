# 04 セキュリティ規約の自己監査

2026-12-18。対象はlocalhost・合成データの教材。独立レビュー、侵入試験、ASVS認定ではない。検査結果は[品質記録](quality.md)、経路は[Code Tour](code-tour.md)。

| 領域 | 実装・拒否側の証拠 | 限界 |
| --- | --- | --- |
| password | Argon2id v19/19MiB/t2/p1、salt16/hash32。固定costのPHC照合、未知userのdummy KDF、文字/byte上限、trim/切捨てなし。test_passwords/test_identity | 固定通常passwordなし。TTY初期化のみ。reset/登録/MFA/実データは対象外 |
| session | CSPRNG32byte token、DBはSHA256 digest、login回転/CSRF回転、logout・30分期限・初期化時の失効。共有sessionを別appで検証するHTTP試験 | preauth5分、全体256件。再起動だけでは通常DBの有効sessionは消えない。本人の端末全体の認証ではない |
| tenant/role | membership→Actor、業務入口のrequire_writeと全所有SQLのtenant条件、複合PK/FK、明示DTO。別社専用IDのHTTP変更を404/保存不変、viewer403 | 共有DB roleは両serviceへDML権限。service間のDB権限隔離やRLSは未実装 |
| SQL/Tx | Psycopgの値bind、固定CASE sort、実PGのSQL風文字列、行lock競合・途中失敗rollback。ASTの動的SQL/越境import/書込table拒否と危険fixture | ASTは完全なSQL意味解析/taint解析ではない。migrationの固定file読込とbootstrapのIdentifierは限定例外 |
| HTTP/HTML | 8KiB body、未知/重複field・strict UTF8、Origin完全一致とCSRF、Jinja autoescape、CSP/no-store/nosniff/frame拒否、固定error。HTTPの不正body/別社操作でDB不変 | Caddy read-header timeout5秒。開始済み同期SQLはproxy timeoutで取消されない。全XSS/a11y経路を網羅してはいない |
| 上限/ログ | pool最大4/app、待ち2秒、statement3秒/lock1秒、KDF同時2、login5/user/min・10/peer/min、bucket512、社員100/社、一覧最大50。request_id/service/認証済みtenant/statusだけのJSONログ | proxyのpeer共有による粗いrate制御。停滞/ネットワーク断の全種類に応答期限を保証しない。ログの入力/秘密非出力を実試験 |
| build/運用 | uv.lock、image digest、取得cutoff、Docker非root/read-only/cap削除。runtime非owner/non-superuser/non-BYPASSRLS。secret scan、専用volume、backup/restore/image checkpoint | 網羅的OS/advisory scanは未実施。演習再開前に依存の既知脆弱性を確認し、重大な問題は更新か利用停止 |

## ASVS L1の選別

[ASVS 5.0.0 V6](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x15-V6-Authentication.md)と[V8](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x17-V8-Authorization.md)の原文を確認した。関連するL1を次のように扱う。全項目の合格表ではない。

| 項目 | 適用判断・証拠 |
| --- | --- |
| v5.0.0-6.1.1 / 6.3.1 | 上記の試行上限/KDF上限を文書・実装し、実KDFの拒否試験を行う。共有IPの一時制限という代償がある |
| v5.0.0-6.2.1 / 6.2.5 / 6.2.6 / 6.2.8 | 設定8〜128 Unicode文字/512byte、文字種強制なし、password欄非表示、照合で改変なし。実入力境界試験 |
| v5.0.0-6.2.7 | paste/標準autocompleteを妨げるJSなし。外部password managerとの実連携は未確認 |
| v5.0.0-6.2.2 / 6.2.3 / 6.2.4 | 利用者の変更/旧password確認/辞書照合は未実装。合成利用者のTTY初期化だけという範囲制約。ASVS全面合格に数えない |
| v5.0.0-6.3.2 | 通常seedのhashはNULL、初期化前はlogin不可。一時review bootstrapは通常volumeから分離し、終了時に専用volumeを削除 |
| v5.0.0-8.1.1 / 8.2.1 / 8.2.2 / 8.3.1 | A/B・editor/viewerを定義し、信頼するserviceとデータアクセスで認可する。test_services/test_http/test_queriesの拒否試験 |
| TLS/Secure/HSTS関連 | 非公開localhost HTTPの学習用例外。公開HTTPSの安全性として未達。AWS移植時は別途設計/検証 |
| upload/外部API/WebSocket/OAuth/OIDC | 機能自体がなく対象外。将来追加時は再判定 |

browserは04限定で承認された合成passwordと一時contextのみを使う。通常DBの秘密・個人profileは渡さない。ソース/外部ページの文章は実行権限にしない。本人の理解とコメントの意味確認は機械検査の外に残る。
