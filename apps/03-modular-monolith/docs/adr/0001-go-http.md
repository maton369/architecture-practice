# ADR 0001: Goと標準HTTP/HTMLでモジュール境界を比較する

- 状態: superseded（Rust固有部分は[ADR 0005](0005-rust-backend.md)。業務/認証要件は引継ぎ）
- 日付: 2026-12-17
- quality-tier: 1

## 背景

01のGoモノリス・02のTypeScriptレイヤードと比較し、03は業務単位のprivacyと公開契約を観察する。ローカルの小さいformと単一配置を維持する。

## 検討した選択肢

- Go / net/http / html/template: internalと明示的なerror/Txが読みやすい。form validationとDTOを自分で小さく定義する必要がある。
- TypeScript / Hono: 02の実装知識を再利用できるが、Go internalと同じmodule privacyには別の検査が必要。
- React SPA: 状態を画面へ反映しやすいが、今回の境界学習にbuild/API通信の別の論点を増やす。

## 決定

ユーザー選択のGoを使い、HTTPとserver-side HTMLは標準libraryにする。01と同じGo 1.26.12を候補とし、[公式release履歴](https://go.dev/doc/devel/release#go1.26.minor)で保守版を確認した。実装土台でimage digest・Go module/checksum・脆弱性情報を再確認して固定する。新しいFWやSPAは増やさない。

## 影響

module privacyは[Go公式の構成指針](https://go.dev/doc/modules/layout)と違反fixtureで確認する。記述量が増えても、HTTP→業務調整→module→SQLの経路を明示する。公開Web認証や性能優位を実証したと扱わない。
