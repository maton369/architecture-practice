# 根拠・仮定・未確認事項

2026-12-15に無料の公開ページを検索・読み取り。会員登録、購入、連絡、投稿、有料API、ブラウザー自動操作なし。顧客のインタビュー/観察/試作利用/有料転換はすべて0件。資料の要約や図は独自作成で、原図の転載はしない。

| ID | 種類と出典 | 確認した範囲 | 確認していないこと |
|---|---|---|---|
| E01 | project-plan。[02要件案](../../.kiro/specs/employee-directory/requirements.md)・[キックオフ](../kickoff.md) | 2画面の社員名簿、層の学習、tenantと主要整合性を扱う計画 | 顧客需要。設計承認・実装は後続の品質記録で管理し、需要の証明とは分ける |
| E02 | public。[Microsoft従業員名簿テンプレート](https://www.microsoft.com/ja-jp/office-pipc-template/result.aspx?id=13291) | 名簿用途の公開テンプレートがある | ダウンロード/実操作なし。特定企業の運用・不満・料金は未調査 |
| E03 | public。[kintone社員名簿アプリ](https://kintone-sol.cybozu.co.jp/apps/022-shain-meibo.html) | 公式の用途紹介がある | 導入実績の裏取り、価格、利用者の不満、現在の設定 |
| E04 | assumption。この文書 | 人物・社数・単価・感情・接触率・粗利率・継続月数・費用を仮定と明示 | 実市場の対象数、課題頻度、支払い意思、LTV/CACの実績は全く未確認 |
| E05 | public。[Google Adsの平均CPA](https://support.google.com/google-ads/answer/6396841?hl=en) | 広告支出をCV数で割る定義。CVは顧客に限らない | 02の広告実績はない |
| E06 | public。[StripeのCAC解説](https://stripe.com/resources/more/cac-in-saas) | 総営業/マーケティング費・顧客、一般的なLTV/CAC3:1の目安 | 02で同じ閾値が適切だという検証はない |
| E07 | public。[SkokのSaaS指標定義](https://www.forentrepreneurs.com/saas-metrics-2-definitions-2/) | LTV式/粗利補正/回収期間、比率の前提条件がある | 書籍の本文の特定の必須式と同一とは確認していない |

市場規模は10,000/1,000/10社という架空の範囲で計算形式を示しただけ。日本の社員名簿市場の統計的な推計ではない。実際の調査なら、地域と業種/企業規模を定義し、対象年が明確な公的企業統計、現行支出、実際の接触経路を調べる。今回の公開用途紹介は、顧客の痛みや代替の欠陥を確認する証拠へ格上げしない。

図表の調査経緯と書籍/公開資料の区別は[調査記録](../../../../docs/research/startup-science-diagrams.md)にある。本サンプルは13種類の運用案を使った例で、書籍そのものが13図を一律に必須指定したという主張ではない。
