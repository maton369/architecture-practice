# 05のキックオフ準備

2026-12-18、ユーザーの05開始・事業面を先に整理・先行stackと重複させない指示による。[Issue #27](https://github.com/maton369/architecture-practice/issues/27)で、この段階の文書化を追跡する。

## 事業から引き継ぐこと

[事業仮説](discovery/README.md)はbusiness-validationのGTM6手順・13図・TAM/SAM/SOM・粗利LTV/CPA/CACを学習サンプルとして作成した。対象は国内5〜10人のWeb制作会社。案件/タスクの担当・状態・期限を揃える仮説とし、仮価格は1社月2,980円。

基準のLTV/CPA=4.768だが、営業時間込みのLTV/CAC=1.4304で3未達。面談/購入/継続の根拠もないため事業化は保留、アーキテクチャ学習は続行する。市場数は仮定で、公開投稿を面談件数へ加算しない。事業検証: 対象外（理由: 合成データで学ぶローカル教材であり、今回の依頼は事業面の簡易な練習。実顧客向けの事業ゲートへsampleを流用しない）。

## 最小の製品と学習目標

「制作案件ノート」。1会社=1tenant、A/Bのeditor/viewer、local login。project/taskのCRUDと完了、検索/filter/sort/page、CSVを業務2画面に収める。顧客招待/外部連携/チャット/成果物/請求/決済/AIは追加しない。

Poolの本質は共有app/DB/tableの行分離。membership由来のTenantContext、アプリ認可、tenantを含むPK/FK/UNIQUE、実DBのENABLE/FORCE RLS、接続再利用後のcontext漏れ防止を省略しない。WHEREを意図的に落としたSQLでも他社へアクセスできないことを、非特権roleで確かめる。

## 技術選定の準備状態

[ADR 0001](adr/0001-distinct-stack.md)のC#/.NET 10 LTS/ASP.NET Core Razor Pages/Npgsql/CockroachDB single-nodeを検証対象とする。言語/FW/driver/DB製品を01〜04から変え、Docker/Composeと共通検査は継承する。まだSDKやDBを導入/起動していない。

次の順にagentが自律レビューして進める。段階ごとのユーザー承認待ちは置かない。別途明示承認が必要なAWS作成/配備、外部サービス/有料調査、実データの範囲は維持する。

1. Docker内の最小技術検証でARM64/採用版/メモリ/RLS/session context/pool再利用を確認。満たせなければ候補を見直す。
2. steeringとrequirements/design/tasks、C#のコメント/nullable/analyzer/formatter/実compilerの拒否検査を決める。ER/図/Code Tour/障害・復旧/CSV境界も計画する。
3. 言語の固定土台を作りproduct-kickoff L1を通過してからTDDで実装。L1未通過を実装済みやTier 1達成と扱わない。

同時1教材、Docker必須、hostへ依存導入なし。新規GitHub Projectsや追加SaaS/クラウド資源を増やさず、単一repoのIssue/PRを使う。既存のAWS図/Terraformは参照で、採用確定時に製品名/portを同期する。

## この段階の検証

Docker内のdiagram_gate --sampleとbusiness_metrics --sampleが成功した。低位/基準/高位の3ケースを同じcheckerで再計算し、基準のTAM178,800,000/SAM17,880,000/SOM429,120円、LTV28,608/CPA6,000/CAC20,000円、比率4.768/1.4304を照合した。sample指定なしでは図表と採算の両方がbusiness modeへの持込みを拒否した。CAC比3に必要な上限9,536円、その他獲得費42,432円/16.9728時間もDecimalで照合。

05のMarkdown10文書の参照/コードフェンス/末尾改行・空白、rootの計画/品質設定/docstring/54試験をDocker内で確認した。Ruffの初回はread-only mount内のcache書込で止まったため、cacheを使わない同じ規則の検査で確認する。最終結果とCIは対応PRへ記録する。

05のmake check、SDK build、DB起動、RLS/ARM64/メモリの実測、図の全rendererでの描画、本人/顧客の理解確認、AWS操作は未実施。文書の作成や算数の成功を実装・事業性の成功へ読み替えない。
