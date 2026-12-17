# 03 実装・検証記録

2026-12-17。agentが実施した技術検証であり、本人の操作・理解を示す記録ではない。最新の集計と未確認は[品質記録](quality.md)を正とする。

## 言語変更と土台

02のPR #16をマージしてruntimeを停止した後、03へ進んだ。ユーザーが承認済みGo設計の後にRust＋Axum＋rusqliteを選択したため、未公開Go試作を削除した。Go試作のRed/GreenをRust検証数へ混ぜない。AWS作成・配備、04以降の実装、hostへの依存導入はしていない。

固定Rust 1.100.1/Linux arm64のDocker dev/runtimeをbuildした。nextest/LLVM coverage/cargo-chef/gitleaksは固定版とSHA-256を検証して導入する。product-kickoff gateは初回にADRの決定見出し4件で拒否され、見出しを修正後にexit 0で通過した。Rust変更はADR 0005、PHC保存は0006、HTMLは0007。

## RedからGreenの記録

| 対象 | 実際のRed | Greenの証拠 |
|---|---|---|
| Rustdoc/依存/所有SQL | 未定義関数のcompile失敗、後続の危険fixture拒否漏れ | codecheck 6試験。private/test説明、禁止依存、他module表、dynamic SQL、uow外bind/commitを検出。doc属性をSQLと誤認しない |
| Cargo/ER | contracts import未定義、生成物同期なし | 補助Python 2試験、migrationを実SQLiteへ適用してER/DDL同期 |
| core/DB | API未定義によるcompile失敗 | 入力境界、複合FK/CHECK、冪等seed、Tx Drop rollback、read-only/backup/restoreを実SQLiteで試験 |
| identity | 未定義API/型から実KDF・registryを追加 | salt/cost/不正PHC/未知user、回転/既存Actor失効、注入clockによる期限、試行/memory上限 |
| module/commerce | 公開APIとuow未定義の失敗 | CRUD/version、在庫と注文の同時確定、途中故障、独立2接続の在庫1、取消し上限のrollback、snapshot/key分離、100商品capとfilter後page |
| HTTP | route/保護/HTML未実装から追加 | CSRF/Origin/不正入力の拒否、A→B専用IDで404とDB bytes不変、viewer403、HTML escape、DB read-only503、flag停止でも再送/取消し維持 |
| UI操作後の通知 | 登録成功の通知がないHTTP assertion失敗 | 固定通知集合を追加し、検索/page維持をHTTPとMCPで再確認 |
| Unicode password | 128個の補助平面文字がHTML maxlength128に収まらないassertion失敗 | HTML maxlength256 UTF16単位＋backend128 Unicode文字/512byte。生成HTMLと実hash照合の試験 |
| 設定時の下限 | 7文字をhashできてしまうassertion失敗 | 設定時8 Unicode文字以上、8文字の許可と短い照合誤入力の通常不一致。ASVSの選別は[監査](security-audit.md) |
| 運用smoke | 専用CLI/API未定義 | 通常DBを使わない実login→注文/再送→取消し→logout、専用DB削除を確認 |
| Gitの誤検知 | commit hookがSQLの主/外部key構文と固定不正入力を秘密として拒否 | 既存.gitallowed方式のpath/全文固定へ限定。27行を許可し、別path/鍵形式の追記は拒否するPOSIX ERE試験をRed→Greenで確認 |
| 共通ツール | Rust検査commandの欠落を検出できないmutation試験失敗 | baselineの実command検査と03のpublished health→CLI起動の順序、共通Python 51試験 |

## 実際の操作

一時MCPのlogin→商品作成/検索→名称/単価更新→在庫補正→数量2注文→取消し→履歴非表示→logoutとB viewer、未知user/誤passwordを実操作した。狭幅とkeyboardも確認し、labelの重複と保存通知を改善した。[UI/UX記録](ui-ux-review.md)は観測と仮説、残す候補、browser/DB撤収を区別する。

runtimeの保持・backup/restore・checkpoint/rollback・destroy/reseed、coverage/benchmark、hosted CIは[品質記録](quality.md)へ実行結果を追記する。通常nextestで除外するui_review_serverは、この一時browser検証のための手動harnessである。

本人の起動/停止/削除、Code Tourの経路説明、[指定変更](exercises.md)のAIなし実施、breakpointによる調査は未確認。agentの試験成功を本人の学習完了に置き換えない。
