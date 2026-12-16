# 実行・演習の記録

日付: 2026-12-15。実装/自動検証の記録であり、本人が操作・理解した記録ではない。全データは合成。業務調査の成功とは無関係。

## Red → Green

| 対象 | Red | Greenと確認内容 |
|---|---|---|
| 独自lint | 診断なしの初期実装でコメント/層の違反fixture4件が失敗 | 宣言自身のJSDocを要求しmodule概要を流用させず、飛越し/逆依存を拒否 |
| repository | API/migration未実装でimport失敗 | 実SQLiteのtenant・一意・Tx・再接続・独立2接続・readonly故障8件 |
| service | 組立てだけの初期classで9件が失敗 | 入力、Unicode、状態、version、番号の予約、viewer、越境、回復9件 |
| HTTP | app未実装でimport失敗。その後は利用者切替の検査に失敗 | Set-Cookieは同名の最後の値を適用する実ブラウザーの規則に合わせclientを修正。Cookie/CSRFも応答から取得し、15件を検証 |
| snapshot | config/snapshot API未実装でimport失敗 | 実SQLite backup→変更→restore、破損で元byte不変、symlink/異schema拒否4件 |
| ER | generator未実装でimport失敗 | 実migrationからPK/FK/DDL/digestを生成し、資料改変を拒否2件 |
| 共通launcher | 02用入口/開発container制御未実装でimport失敗 | Go/Node入口、checkpoint、同教材toolsの識別、別教材拒否を含む9件 |
| Tier metadata | 02の不一致を旧baselineが見逃して新試験が失敗 | 実装済み02もmetadata/lock/ignore/scanを確認。既存01条件も維持 |

ER生成と起動を同時に呼ぶ試行ではlauncherが排他拒否した。生成資料の既存fileを途中出力で壊さないよう、一時fileへ出力し成功時だけ置換する手順へ修正した。排他を外して成功扱いにしていない。

## 自動検証

Docker内の`make check`で型検査、ESLint（警告0）、Prettier、アプリ/独自検査47件、production build、実migrationとER/DDLの同期、gitleaksを確認した。rootの計画検査（49文書・25計画・161 HCL）、品質baseline、Python docstring、37件のPython試験、Ruff検査/整形も成功。Tierの静的検査7/7はファイル条件の確認であり、本人の理解やGit commitの証明ではない。

API/設定理由のコメント補足後にも上記検査を再実行して成功した。02の文書参照、Mermaid静的検査、spec check、product-kickoff L1 gate、Docker内の`make pre-commit`も成功。最終ソースのruntime imageをbuildし直して再起動し、HTTP/DB healthは正常。図の実レンダリングとGitHub CIは未実施。

HTTP結合試験はHonoのFetch境界と実SQLiteを通す。CLI smokeは別途、実行中containerへTCPで接続してCRUD、状態/version、他社read拒否、viewer登録拒否を確認した。G01〜G06の細かな全拒否パターンは結合試験の範囲であり、すべてを実TCPで繰り返したとは扱わない。本番依存の`npm audit --omit=dev --audit-level=high`は検出0（OS全体の監査ではない）。

起動/停止/backup/restore/checkpoint/read-only故障/rollback/destroy/再起動の19操作はすべて成功した。以下はinspectの全状態込み件数。smokeが作る自社社員も数える。

| 時点 | A | B | 確認したこと |
|---|---:|---:|---|
| backup前 | 25 | 2 | 停止してsnapshotを作成 |
| backup後のsmoke | 26 | 2 | 自社だけが増える |
| restore後 | 25 | 2 | snapshot時点へ戻る |
| read-only起動 | 25 | 2 | read 200、write 503 |
| rollback後のsmoke | 26 | 2 | 正常image/設定で再び書ける |
| destroy後に再起動 | 24 | 2 | 初期合成seedを再生成 |

app稼働中のbackupと、02稼働中の01起動はlauncherが拒否した。他のMySQL containerは操作していない。runtimeはNode 26.12.1/Linux arm64、UID/GID 1000、read-only root、512MiB上限、外向き通信なし。compilerとfirst-party srcはruntimeに含まれない。idle時の`docker stats`は25.66MiB/512MiB・8 PIDs（1時点の観測で、最大使用量/性能保証ではない）。

ブラウザー自動操作・実AWS利用・Git commit/pushは行っていない。以下の人による確認を残すため、総合Tier 1完了は宣言しない。

## 2026-12-16: TSDocと型検査の検出力

SkillsにはTypeScriptのTSDocとNodeのTier 1 CI型チェックが既に要求されていたが、02はJSDoc存在検査だけでTSDoc構文を検査していなかった。未知タグ/param書式違反を渡す試験が失敗するRedを確認した後、開発専用のeslint-plugin-tsdoc 0.5.4を固定し、`tsdoc/syntax: error`を追加した。宣言はTSDoc、module概要は通常block、JS/mjsはJSDocとする。標準APIの一般説明を削り、採用理由・契約・防御/設定理由は維持した。

設定文字列の存在だけを見る旧試験を置き換え、実tsconfigと実TenantContextをcompilerへ渡す拒否試験を追加。暗黙any、undefined、未確認配列、optional、unknown、readonly変更を拒否し、絞込み後の正常例は通る。実ESLintでも明示any、unsafe assignment/member/call/return、未処理Promiseを拒否する。これらを含む50件、型/lint/整形、production build、ER同期、secret scan、共通37件/Python lint/計画検査が成功した。

CIのchecks02は同じ`make check`を呼ぶ。GitHub上の実行は未実施。Skillsのcheck_tier.pyは静的補助検査であり、型安全性を実行して証明するcheckerではない。型だけで外部入力や認可・業務整合性まで保証するとは扱わない。

## 2026-12-16: main.goを見本にした説明形式

01のmain.goと同じ構成で、02のmodule概要を責務・呼出元・依存先・処理経路・副作用の段落へ揃えた。主要な関数の入力・拒否・保存の確定点・後片付けの契約をTSDocに補足し、単純な関数は短い説明を保った。固定の見出しを全関数へ機械的に付けず、計測によらない上限は演習用の暫定予算として説明する。

変更前後の25 TS/JS fileを位置・コメントを除く型付きASTとcompiler directiveで照合し、処理と型の一致を確認。CSSのコメント外も一致した。Docker内make checkの50件、型・ESLint/TSDoc・整形・ER同期・secret scan、共通Python37件とRuffが成功した。01のコメント変更はPR #8でマージしたが、02の実装は引き続き未コミットとして保持する。

説明形式の正本は[COMMENT_STYLE](../../../docs/COMMENT_STYLE.md)。human-maintainabilityのlearning-commentsにも同じ形式を記録した。browserの実描画と本人の理解の未確認は継続する。

## 2026-12-16: 復旧imageの識別と実装の最終確認

正常checkpointが可変のlatestを保存し、稼働containerのimageと一致しないことをレビューで発見した。baseline欠落でも先にappを停止していた。追加のlauncher試験は修正前に14件中7失敗（subtestを含む）となり、Redを確認した。稼働container ID・実image ID・同じcontainerのhealthを結び付け、rollbackはimage準備後に停止する順序へ修正した。

実Dockerでもlatestと稼働imageを異なる状態にして、正しい実imageだけがbaselineへ保存されることを確認した。タグを失った元imageをDockerが参照できない状態ではcheckpointは失敗し、別latestへ代替しない。新規起動後の登録済みimageではcheckpointが成功した。元imageの参照不能とhealth失敗を扱う回帰試験も残す。

最終のDocker内make checkは、アプリ/検査50件・共通Python43件・型/ESLint/TSDoc/整形・ER同期・secret scan・計画検査が成功した。公開予定の423 file（約1.20MB）も別途secret scanで漏えい検出0。

最新runtimeで実TCPの正常CRUD・状態/version・越境/role拒否を確認し、readonly volumeではread成功/write503を検出した。修正したrollbackでhealthyへ復旧した。既存DBを保持して再起動し、01と無関係なMySQL containerは操作していない。2026-12-16の本番依存npm auditは検出0。実装Issueは[#9](https://github.com/maton369/architecture-practice/issues/9)で管理し、ソース・lockとHosted CIの証拠を実装PRへ残す。

## 2026-12-16: Gitへの記録とGitHub CI

[実装commit cb9b2ff](https://github.com/maton369/architecture-practice/commit/cb9b2ff0dec4f51753c777e9d07f0fb47d1faf3d)に02の実装・lock・教材と復旧修正を記録し、[PR #10](https://github.com/maton369/architecture-practice/pull/10)へpushした。[CI #49704421031](https://github.com/maton369/architecture-practice/actions/runs/49704421031)は同じheadで02 Docker検査、共通/01検査、配備なし確認の全3 jobが成功した。記録追記後の最新headの結果はPRを参照する。上記の「未コミット」「GitHub CI未実施」はそれぞれの作業時点の記録である。

公開commitでもローカルのDocker内make checkを再実行し、アプリ/検査50件、共通Python43件、型/ESLint/TSDoc/整形/build/ER同期/secret scan/計画検査が成功した。commit hookのgit-secretsとDocker pre-commitも有効なまま通過した。初期DDLと生成ERの誤検知だけをpath・完全行で許可し、10行すべての境界と架空access-key形式の拒否を確認した。実描画と本人の理解確認は未確認のまま維持する。

## 2026-12-16: PCからのHTTP到達を修正

container内の実TCP試験が成功しても、PCからの18002接続は失敗していた。Engine 29.9.2ではinternal-only接続のPortBindings要求が保存されても実公開portは空だった。専用bridgeへ変更し、127.0.0.1:18002→8080の公開、hostからのhealth 200、host確認後のCRUD smoke成功を確認した。通常の停止/起動で既存volumeは保持した。他のMySQL containerは変更していない。上記の外向き通信なしという記録は修正前の構成に限り、現在はnetwork強制遮断を保証しない。

host healthのtimeout・最大本文長・状態/JSON検証・接続解放と、到達失敗時にCRUDへ進まないことを追加試験で確認した。launcher18試験が成功。GitHub CIへも起動→host/CRUD smoke→常時停止を追加した。最終headの結果はPR #10を参照する。

## 2026-12-16: 既存の秘密検査設定の復元

PR #10同期後の差分確認で、02用の許可追加時に既存01用の`.gitallowed`を上書きしていたことを確認した。全ファイル検査の誤検知はこの回帰によるものであり、既存環境の問題という先の説明を訂正する。01の許可行を元のまま復元し、02分を追記する形に修正した。01・02の実DDL12行の許可と、別path/追記値を許可しない試験を追加し、修正前の2失敗から2試験成功を確認した。既存01の許可全体は元のファイルと一致することも照合した。全ファイルのgit-secrets検査と架空access-key形式の拒否が成功した。

## 本人の操作・理解

- 手動の起動/停止/削除: 未確認。
- ブラウザーでの実描画/主要操作: 未確認。ホスト自動操作は禁止のまま。
- 5〜8地点での経路の説明: 未確認。
- AIなしの変更と影響範囲の説明: 未確認。
- 内容/コメントの意味についての人のレビュー: 未確認。
