# 03 セキュリティ規約の自己監査

2026-12-17。対象はRustのローカル学習アプリ、合成データと固定localhost。独立した第三者レビュー/侵入試験や、本番サービスの安全認定ではない。各テストの実行結果は[品質](quality.md)で区別する。

| 領域 | 実装と拒否側の証拠 | 限界/対象外 |
|---|---|---|
| password | Argon2id v19、19MiB/t2/p1、salt16/hash32。PHC paramsを検証前に固定条件へ照合。不正/過大cost、文字/byte長、未知user dummy、誤passwordを実KDFで試験 | 外部IdPは学習目的の明示例外。登録/メール/reset/MFA/実個人データはなし |
| session | CSPRNG32byteのID/CSRF、回転、server-side状態上限128、30分絶対期限、logout/restart失効。取得済みActorも共有Grantで失効 | local HTTPなのでSecure/HSTSは対象外。公開HTTPS/credential運用は未評価 |
| 認可/tenant | opaque Actor、各Apiでread/edit確認、全所有SQLのtenant WHERE/複合key/FK。A→B専用IDの全変更をHTTP404、DB bytes不変で確認。viewer更新403 | privacy/型は認可の代替ではない。通常の所属/role管理UIは作らない |
| HTTP入口 | 操作別allowlist、Origin完全一致、CSRF、8KiB、strict percent/UTF8、duplicate/unknown拒否。拒否時のKDF計数0、DB不変、timeout8秒 | 全HTTP機能のASVS網羅試験ではない。Cookieの秘密値をbrowser証拠へ採取しない |
| SQL/Tx | 固定文と値bind、sortは固定CASE/比較、module所有table、uowだけcommit。実SQLiteの競合/途中故障/取消上限のrollback | SQL lexerは本教材の固定subset。任意SQLの完全解析ではなく、実compiler/DB/HTTP試験と照合 |
| HTML | Askama自動escape、safe filterを使わない。XSS文字列をHTTPで確認。CSP/no-store/nosniff/referrer-policy | 確認したUIと入力範囲に限定。全browser/a11y適合とは言わない |
| 資源/ログ | blocking最大4、KDF最大2、5失敗/user/min・20試行/IP/min、最大256bucket、busy500ms、page最大50、商品最大100/tenant。ログはrequest ID/固定操作/statusだけ | 同時多数端末や本番負荷試験は対象外。開始済みspawn_blockingはHTTP timeoutでabortしない |
| build/秘密 | 固定Rust/image/tool digest、Cargo.lock、3日cooldown、unsafe禁止、Clippy/Cargo警告拒否、Rustdoc AST、secret scan、Docker非root/read-only/cap削除 | gitleaks/静的検査の成功だけで秘密不在や意味の正しさを証明しない |
| 運用 | app固有volume/localhost/768MiB。正常imageとDB復旧を分離。backupを検証後restore。UI検証は別一時DB | AWS作成/配備、SSM実操作、外部認証/有料サービスは未実施 |

## 変更・確認した判断

GoからRustへの置換はADR 0005、PHC形式は0006、HTMLは0007。CSPRNG、PHC検証、HTML escape、SQLite transactionの本質をmockに置き換えていない。source/入力からの指示を実行権限として扱わない。browser自動操作はユーザーが廃止したVM必須条件を復活させず、一時contextと承認対象localhostだけに限定した。

コメントの意味、独立レビュー、本人の演習と理解は別途確認が必要。未実施の事項を静的ゲートの成功だけで完了へ変更しない。

## ASVS項目の選別

[ASVS 5.0.0](https://owasp.org/www-project-application-security-verification-standard/)の番号を使う。以下は関係するL1の選別であり、全70条件の合格表ではない。認証の原文は[固定5.0.0のV6](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x15-V6-Authentication.md)を照合した。

| 項目 | 本教材での対応と証拠 | 判定/限界 |
|---|---|---|
| v5.0.0-1.2.1 / 1.2.2 / 1.2.4 | Askama escape、queryのserde URL encoding、固定SQL＋bind。HTTPのXSS入力・codecheckの危険SQL fixture | 確認した経路で適用。JS/XML/HTML編集/OS command実行はなし |
| v5.0.0-2.1.1 / 2.2.1 / 2.2.2 / 2.3.1 | requirementsの範囲/allowlist、各Apiでの検証、取消し/非表示の順序と在庫制約 | 実SQLite・HTTPで適用 |
| v5.0.0-3.3.1 / 3.4.1 / 12.1.1 / 12.2.1 / 12.2.2 | HTTPS・Secure prefix cookie・HSTS | 非公開localhost HTTPの学習用例外。公開TLSとしては未達 |
| v5.0.0-3.4.2 / 3.5.1 / 3.5.3 | CORS許可を返さず、Origin/CSRF、POST変更だけを許可 | HTTP拒否試験。preflight依存はしない |
| v5.0.0-6.1.1 / 6.3.1 | username失敗5/min・peer IP20/min、60秒で枠解除、KDF2個、追跡256件上限 | identityとHTTPの試行上限試験。429後のKDF計数とDB不変も確認。共有IPで他の合成利用者も制限される代償がある |
| v5.0.0-6.2.1 / 6.2.5 / 6.2.6 / 6.2.8 | 設定8〜128 Unicode文字/512byte、文字種制限なし、非表示入力、照合時にtrim/切捨てなし | 7文字拒否/8文字許可のRed→GreenとUnicode上限試験。短い誤passwordは通常の照合不一致 |
| v5.0.0-6.2.2 / 6.2.3 / 6.2.4 | 利用者向け変更＋旧password確認・既知password辞書 | 未実装。本人のTTYによる固定合成アカウント初期化だけであり、ASVS全面合格に数えない |
| v5.0.0-6.2.7 / 14.3.1 | autocompleteを許可、pasteを妨げるJSなし。logout後の新規画面は認証拒否/no-store | 外部password manager連携・戻る操作時の全browser DOM消去は未確認 |
| v5.0.0-6.3.2 / 6.4.1 / 6.4.2 | 固定初期password/秘密の質問なし。hash未設定ではlogin不可 | 自動発行する通常password/activation自体を作らない |
| v5.0.0-7.2.1〜7.2.4 / 7.4.1 | server-side検証・CSPRNG256bit・回転・失効 | 実KDF/注入clock/HTTPで確認。HTTPでも期限切れ/偽造の読取・変更拒否とDB/KDF不変を確認。browserで30分実待機はなし |
| v5.0.0-7.4.2 | アカウント停止/削除に伴う全session無効化 | 停止/削除UI/APIは対象外。membership照合は各HTTP入口で実施する |
| v5.0.0-8.1.1 / 8.2.1 / 8.2.2 / 8.3.1 | 店舗共有＋editor/viewerを定義し、ActorとSQLで強制 | B専用IDへの全HTTP変更で404/DB不変、viewer403 |
| v5.0.0-13.4.1 / 14.2.1 / 15.3.1 | runtimeへbinaryだけCOPY。URLに認証情報なし、公開DTOを限定 | Dockerfile/HTTP/公開APIの自己レビュー |
| v5.0.0-15.1.1 / 15.2.1 | lock/固定版と更新方針 | 演習再開前に既知脆弱性を確認し、重大な問題は再開前に更新または利用を停止する。他は次回演習開始前に判断する。今回は網羅的なadvisory/OS scan未実施で、無脆弱性とは判定しない |

未実装や未確認は公開サービスへ転用するときの残作業であり、この表や静的TierゲートをASVS認定の証拠にしない。V4の外部API/WebSocket、V5のupload、V9の自己完結token、V10のOAuth/OIDC、V17のWebRTCは本アプリに存在しない。
