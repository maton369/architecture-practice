# 03の事業仮説：小規模な文具卸の受注・在庫管理

2026-12-17の追加指示によりagentが選定した学習用設定。03は既に実装・技術検証済みで、事業面の説明を後から補足した。**自社の市場数・価格・費用・人物・感情は仮定**。その後、公式公開資料3件を確認して[簡易事業計画](business-brief.md)を補足した。面談・申込・購入は0件、実際の調査予算/広告支出は0円である。

| 決めたこと | 内容 |
|---|---|
| 顧客/支払者 | 単一拠点・2〜5人・取扱商品100品以下を想定する文具卸の経営者 |
| 利用者 | 電話/FAX等の受注を入力する担当者editorと、確認するviewer |
| 課題仮説 | 受注と在庫の二重転記、在庫確認待ち、取消し時の戻し忘れ |
| 提供価値 | 受注と在庫を一緒に確定し、再送や取消しでも数量が食い違わない |
| 仮の商品名/価格 | 「文具受注ノート」、1店舗月額4,980円・税抜の定額SaaSを想定 |
| 初期の届け方 | まず作業確認と個別デモを想定。広告投入は保留。接触先/許諾/反応は未確認 |
| 教材の提供範囲 | ローカル合成データ、単品の代理受注、商品/在庫/注文、ログインと店舗/役割分離 |

SaaSの月額は事業モデルの仮定で、DBの商品単価や実際の課金機能ではない。カート・請求/決済・配送・外部連携を追加しない。

読む順番は[簡易事業計画と今回の判断](business-brief.md) → [市場とGTM F01〜F05](market.md) → [事業モデル F06と採算](model.md) → [顧客理解 F07〜F11](customer.md) → [体験/画面 F12〜F13](solution.md) → [根拠と限界](evidence.md)。13種類を4文書へまとめ、全図をhypothesisとして登録する。

| 算定項目 | 仮定からの結果 | 判断 |
|---|---|---|
| TAM / SAM / SOM | 298,800,000 / 29,880,000 / 1,195,200円・年 | 実市場の推計ではない。対象店舗数×年59,760円 |
| 粗利LTV / CPA / CAC | 47,808 / 6,000 / 20,000円・店舗 | 同じ仮の12か月獲得群。有料契約をCVとする |
| LTV > CPA | 47,808 > 6,000 | 仮定上true |
| LTV / CPA ≥ 3 | 7.968 | 仮定上true |
| LTV / CAC ≥ 3 | 2.3904 | false。営業工数を含めると基準未達 |
| 事業としての実証 | 面談・顧客の操作・購入0 | 未検証。事業用ゲートの合格にはしない |

## 要件への引継ぎと自律判断

[SDDの委任運用](../../../../docs/SDD_WORKFLOW.md)に従い、今回の段階判断はagentが行う。ユーザー本人の新たな要件承認や顧客検証とは呼ばない。

| 段階 | 2026-12-17のagent判断 | 参照先 |
|---|---|---|
| 事業の題材 | 上記の仮説を説明用に採用。実事業の開始は判断しない | 本書、[ADR 0008](../adr/0008-business-learning-context.md) |
| 要件 | 既存45条件で題材を表現できる。追加機能0、既存条件を維持 | [requirements](../../.kiro/specs/commerce/requirements.md) |
| 設計 | 商品/在庫/注文の境界と同一Txが価値仮説に対応。Rust/SQLite/Dockerを維持 | [design](../../.kiro/specs/commerce/design.md) |
| tasks | 事業サンプル・引継ぎ・静的検査を追加し、確認待ちを挟まず進行 | [tasks](../../.kiro/specs/commerce/tasks.md) |

主な対応は、商品/在庫管理が要件2・3.5、受注と在庫の原子性が1.3・3.1、再送が4、照会が5、店舗/役割が6、ローカル運用が7、ログインが9。商用で複数明細の注文や会計連携が必須と分かれば、今のMVPとのずれを調べ直す。

## 再計算と検査

入力は[diagrams.json](diagrams.json)と[metrics.json](metrics.json)。両方mode=learning-sample。repoルートから以下を実行する。SkillsがないPCでも文書と計算式は読めるが、この専用検査にはbusiness-validationのscriptsが必要。

```sh
make -C apps/03-modular-monolith setup
docker run --rm --network none --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --mount type=bind,source="$PWD",target=/workspace,readonly \
  --mount type=bind,source="$HOME/.agents/skills/business-validation/scripts",target=/skill,readonly \
  --entrypoint sh arch-03-modular-monolith-dev:local -c \
  'python3 -I /skill/diagram_gate.py /workspace/apps/03-modular-monolith/docs/discovery --sample && python3 -I /skill/business_metrics.py /workspace/apps/03-modular-monolith/docs/discovery --sample'
```

sample検査は形式・計算だけを確認する。事業用modeでは拒否される状態を維持する。数値を変更するときはJSONを正とし、本書と各表も再計算する。本人の理解と実際の顧客検証は未確認である。

## 検証記録

2026-12-17、Docker内のdiagram_gate/business_metricsのsample検査が成功し、上の算定と一致した。両方ともsample指定なしでは「modeはbusinessが必要」で拒否されることを確認した。spec_check、文書参照、make check（Rust 42試験・doctest 5件・補助Python 2件・共通Python 51件、型/lint/整形/ER/secret scan）も成功した。図の全rendererでの描画と、顧客/本人の評価は未確認。

今回の追跡は[Issue #19](https://github.com/maton369/architecture-practice/issues/19)。agentは題材・要件対応・設計維持・tasksと検査結果をレビューし、この学習範囲で進めると判断した。ユーザー本人の段階承認を追加取得した意味ではない。

同日の[Issue #21](https://github.com/maton369/architecture-practice/issues/21)で公式3ページの代替調査と簡易事業計画を補足した。sample図/採算検査は再び成功し、metrics.jsonからDecimalでCAC上限15,936円・その他獲得費198,720円・削減額81,280円・79.488時間を照合した。Dockerのmake checkも再実行して成功した。入力仮定と13図のhypothesis判定は維持し、商用化/広告は保留とする。実顧客の検証は行っていない。
