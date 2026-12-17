# ADR 0007: AskamaでHTMLを生成する

- 状態: accepted
- 日付: 2026-12-17

## 背景

承認済みHTML form/サーバー生成画面をRustへ移す。入力値のHTML escapeを手書きで反復せず、型検査できるtemplateを使う。

## 検討した選択肢

- format!によるHTML組立て: 依存は減るが、各表示箇所のescape漏れと可読性の負担が増す。
- Askama 0.16.1: templateとcontextをコンパイル時検査し、HTMLを自動escapeする。
- SPA: 画面境界・認証状態・追加toolchainを増やすため採らない。

## 決定

Askama 0.16.1を固定し、HTML templateと小さいcontext型を使う。利用者入力へsafe filterやescape無効化を使わない。外部JS/CSS/CDNを使わず、ローカルCSSと標準formで操作する。

## 影響

Cargo.lockとDocker buildの依存が増える。XSS拒否と入力保持をHTTP/実browserで確かめる。templateの型検査成功だけでUI/UXや説明の分かりやすさを保証しない。

参考: [Askama](https://docs.rs/askama/0.16.1/askama/)。確認日2026-12-17。

HTML maxlengthはUTF-16 code unitsで数えるため、password fieldは256にする。backendは128 Unicode文字/512byteを引き続き強制し、初期化で受理した128個の補助平面文字をHTML側で切らない。[MDN maxlength](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/maxlength)を確認し、HTTPから生成したinput属性とbackend有効値の整合試験でRed→Greenを確かめる。
