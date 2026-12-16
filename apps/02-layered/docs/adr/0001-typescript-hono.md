# ADR 0001: TypeScriptとHonoで3層を追う

- 状態: accepted（言語/主要stackは2026-12-15ユーザー選択。内部契約はdesignで確認）。quality-tier: 1。

## 背景

01のGoと異なる言語でレイヤードを学ぶ。指定のCRUDとtenant整合性を2画面に収める。

## 検討した選択肢

- TypeScript/Node/Hono: 型付きの層間契約と小さなHTTPルートを追える。型を実行時に検証する仕組みが必要。
- Go継続: 01と実装を比較しやすいが、別stackという今回の目的を満たさない。
- Rust/Axum・Python/FastAPI: 有効な候補。今回はユーザーがTypeScriptを選択した。

## 決定

Node 26.12.1、TypeScript 6.0.3、Hono 4.13.27、@hono/node-server 2.1.12、Zod 4.6.7。Honoはnpm latest-4の保守版を選び、5系への移行学習は含めない。標準のnode:test、明示SQL、ESM、named exportを使う。2026-12-15に公開registryと[Hono公式](https://hono.dev/docs/getting-started/nodejs)で確認。Skillsのbackend/Node Tipsは選定の補助として読み、Workers専用の設定は持ち込まない。

## 影響

型チェックは実行とは別に必須。serviceは具体repositoryに依存し、Clean/Hexagonalとの比較点を残す。多数の画面やORM/DIを追加しない。
