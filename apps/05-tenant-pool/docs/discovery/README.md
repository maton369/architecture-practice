# 05の事業仮説と開発への引継ぎ

2026-12-18。05開始指示に従い、実装前にbusiness-validationのGTM6手順・13図・市場/採算を整理した。**mode=learning-sample**であり、顧客需要・購入・継続の検証完了ではない。面談/申込/購入は0件、調査費と広告実支出も0円。学習教材として進み、商用化は保留する。

読む順は[Plan A](plan-a.md) → [市場・GTMとF01〜F06](market.md) → [顧客仮説F07〜F11](customer.md) → [体験F12〜F13](experience.md) → [採算](economics.md) → [根拠台帳](evidence.md)。検査入力は[diagrams.json](diagrams.json)と[metrics.json](metrics.json)。全13図をhypothesisとし、公開投稿を面談人数へ加算しない。

## 今回決めたこと

| 項目 | 判断 |
| --- | --- |
| 題材 | 「制作案件ノート」。国内5〜10人のWeb制作会社が社内案件の担当・状態・期限を揃えて確認する |
| 支払主体/仮価格 | 1社を1tenantとし、1社月2,980円・税抜。課金は実装しない |
| 最小機能 | project/taskのCRUD、タスク完了、検索/filter/sort/page、自社分CSV、ローカルlogin、editor/viewer |
| 差別化の仮説 | 日々の確認とCSV持出しを狭い画面で完結。単純さだけで既存製品より優れるとは未確認 |
| 市場 | 仮の5,000社/500社/12社からTAM1億7,880万円・SAM1,788万円・SOM42万9,120円の年換算額を算出。実市場推計ではない |
| 採算 | 基準LTV28,608円、CPA6,000円、CAC20,000円。LTV/CPA=4.768だがLTV/CAC=1.4304で未達 |
| 判断 | アーキテクチャ学習は続行。事業化/広告出稿は保留。実顧客の根拠と獲得工数を確かめるまで市場選定を実証扱いしない |

13図はbusiness-validationの既定に沿う学習例としてdocs/businessの外へ置く。段階判断は[SDD委任運用](../../../../docs/SDD_WORKFLOW.md)に従うagent判断であり、本人の理解/顧客の合意ではない。個人情報の取得、募集/DM、契約、SaaSの試用登録、有料API、AWS配備は行わない。

## 技術への引継ぎ

01〜04のGo/TypeScript/Rust/Python、SQLite/PostgreSQL serverを避け、**C#/.NET 10 LTS＋ASP.NET Core Razor Pages＋Npgsql＋CockroachDBのsingle-node**を採用候補とする。[ADR 0001](../adr/0001-distinct-stack.md)に代替案と実装前の確認条件を記録した。Docker/Compose、HTML/CSS、共通検査という既存の必須手段は継承する。

Poolは共有app/DB/tableを意味する。RLSを実DBで実行し、アプリの認可・tenant複合key/FK・接続再利用の分離と併用する。PostgreSQL互換protocolを使っても、04のPostgreSQL serverを再利用する案ではない。ARM64 image、採用版のRLS/session設定、外部通信なし、メモリ上限はまだ実測していない。DBを変更してRLSを省く判断はしない。

今回は事業面と技術選定の文書まで。新stackの導入・05のapp/DB起動・実装・L1ゲート通過は未実施。次工程はDocker内の最小技術検証→steering/spec/ADR確定→L1→TDD。要件/設計ごとの許可待ちは置かず、既存の委任運用を継承する。

## 形式と計算の検査

専用checkerはbusiness-validationのscriptsをread-onlyでDockerへ渡して実行する。本人のhostへPython packageを追加しない。sample指定なしで拒否されることも確かめる。

```sh
docker run --rm --network none --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --mount type=bind,source="$PWD",target=/workspace,readonly \
  --mount type=bind,source="$HOME/.agents/skills/business-validation/scripts",target=/skill,readonly \
  --entrypoint sh arch-04-service-based-dev:local -c \
  'python -I /skill/diagram_gate.py /workspace/apps/05-tenant-pool/docs/discovery --sample && python -I /skill/business_metrics.py /workspace/apps/05-tenant-pool/docs/discovery --sample'
```

上は既存の検査imageを一時利用する文書検査で、05がPythonを採用する意味ではない。他教材のruntimeを起動せず、05の新依存も導入しない。検査結果は[kickoff](../kickoff.md)へ実行後に記録する。形式/算数の合格と実事業の合格は分ける。
