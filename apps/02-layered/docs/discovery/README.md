# 02 社員名簿：事業検証を学ぶ簡易サンプル

作成日: 2026-12-15。**事業検証は対象外のまま**。ユーザー指定の学習教材を事業化する場合の図表・算定の練習であり、顧客調査済み・需要あり・実装承認済みという意味ではない。市場/費用/人物/感情はすべて仮定。実際の調査予算・支出は0円。広告、課金、外部認証、クラウドを導入しない。

読む順番は[市場選定 F01〜F05](market.md)→[キャンバスと採算 F06](model.md)→[顧客理解 F07〜F11](customer.md)→[解決策 F12〜F13](solution.md)→[根拠と未確認](evidence.md)。13種類を4文書にまとめた。原著の図版は使わず、この社員名簿用の独自の簡略図を作成した。

| 算定項目 | 説明用の計算結果 | 判定 |
|---|---|---|
| TAM / SAM / SOM | 1.2億 / 1200万 / 12万円・年 | 仮の社数×年間1.2万円。実市場の推計ではない |
| 粗利LTV / CPA / CAC | 9,600 / 3,200 / 4,000円・社 | 継続期間・獲得費用とも架空 |
| LTV > CPA | 9,600 > 3,200 | true |
| LTV / CPA ≥ 3 | 3.0 | 仮定上は達成 |
| LTV / CAC ≥ 3 | 2.4 | 未達。広告費だけで判断できない |
| 事業検証 | 面談0・試作を試した人0・購入0 | 未検証。学習サンプルはゲート不合格 |

## 再計算・確認

入力は[diagrams.json](diagrams.json)と[metrics.json](metrics.json)。`schema_version=1`、`mode=learning-sample`で、図はすべてhypothesis。数値を変更するときはmodel.mdの表も更新する。

```sh
python3 -I ~/.agents/skills/business-validation/scripts/diagram_gate.py apps/02-layered/docs/discovery --sample
python3 -I ~/.agents/skills/business-validation/scripts/business_metrics.py apps/02-layered/docs/discovery --sample
```

この2コマンドの成功は図表形式と算定の確認だけ。`--sample`を外すとmode違いで失敗する。business_gate.pyにはsampleを受け入れる経路を用意しない。実事業用のdocs/businessへコピーして状態だけsupportedに変えるのも不可。架空の観察や面談を実施済みと記録しない。

02の本来の進行状態は[キックオフ記録](../kickoff.md)を正とする。後続の承認でTypeScript/Docker版を実装したが、事業検証対象外と市場/採算の仮説扱いは維持する。最新の技術検証と本人の未確認事項は[品質記録](../quality.md)を参照。このサンプルの料金や獲得経路は実装要件に追加しない。

## 検証記録（2026-12-15）

- Skillsの単体試験16スクリプト・246件成功。図表/採算/統合の69件は、欠落、placeholder、根拠切れ、相対画像、架空例の事業流用、0除算、CVの意味、3倍境界を含む。
- Skillsの形式/相対リンク、読み込み予算、文書参照、Mermaid静的検査、glossary、技術一覧の整合、dev-tips形式を確認。既存のリンク切れと予算超過も、参照修正と詳細の移動で解消した。
- 上の2つのsampleコマンドはexit 0。--sampleなしはmode違いでexit 1。02のbusiness gateも事業用資料なしでexit 1となり、学習例を合格へ変換しない。
- rootの計画検査、Python単体試験31件、Ruff lint/整形、差分空白、02の文書参照、追加Mermaidの静的検査は成功。
- repository全体の文書参照検査は、変更していない18-event-sourcing計画の将来のDBパス2箇所で未達。サンプルの参照は成功したが、全体成功とはしない。
- Mermaidの実描画、画面操作、本人の理解確認は未実施。変更していないast-grepテンプレートのnpx試験は依存取得を伴うため今回未実施。この調査段階では02のアプリが未実装だったため、build/test/Tier判定は対象外とした。後続実装の結果は現在の品質記録を参照。
