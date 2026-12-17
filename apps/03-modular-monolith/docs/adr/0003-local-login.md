# ADR 0003: 合成アカウントをArgon2idとserver-side sessionで認証する

- 状態: superseded（Rust固有部分は[ADR 0005](0005-rust-backend.md)。業務/認証要件は引継ぎ）
- 日付: 2026-12-17
- quality-tier: 1

## 背景

03以降は02の合成利用者選択ではなく、passwordを実検証する。ユーザー指定のローカル完結・外部認証禁止・合成データを維持する。外部委譲を推奨するSkillsに対するこの教材限定の例外は[共通契約](../../../../docs/COMMON.md#03以降のローカルログイン)へ記録した。

## 検討した選択肢

- 外部IdP: 保守の負担を委譲できるが、今回の外部認証禁止に合わない。
- 固定利用者の選択: 02の認可試験には使えるが、今回のpassword検証を学べない。
- Argon2id＋ランダムなopaque session: passwordのKDFとsessionを別に説明できる。入力・費用上限・失効を自分の境界で守る必要がある。
- JWT: service間で検証しやすいが、この単一appでは失効/鍵管理の論点を増やす。

## 決定

golang.org/x/crypto/argon2のIDKeyとcrypto/subtleの比較APIを使う。初期costはm=19,456KiB・t=2・p=1、salt16byte、hash32byte。DBにalgorithm/version/costとsalt/hashを別項目で持ち、可変costの未検証な文字列を受けて大きなメモリを確保しない。costは固定し、Dockerで実測して増減の理由を残す。KDF自体を実装しない。[OWASPの推奨](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)と[IDKey仕様](https://pkg.go.dev/golang.org/x/crypto/argon2)を2026-12-17に確認した。依存の具体版/checksumは土台で検証・固定する。

合成username/membershipをseedし、passwordはDocker内の対話init-authで非表示入力してhashだけ保存する。非表示入力も保守された既存APIを使う。passwordのファイル保存・引数・env・固定README記載をしない。初期化済みaccountをseedで上書きしない。Webの登録/再設定・実アカウントは提供しない。試験用passwordは独立DBの合成fixtureとして扱い、本人のpasswordを自動操作へ渡さない。

sessionはCSPRNG 32byte、server-side、最大128件、絶対期限30分。login成功時にID/CSRF回転、logoutと再起動で失効し、旧Actorの再利用も拒否する。業務要求の入口でmembershipを再確認する。Actorの認証状態/tenant/roleは非公開fieldで保持し、module APIでも期限/失効/roleを確認する。

未知利用者もdummy hashで検証し、誤passwordと同じ401/文言へ戻す。初期上限はusernameごとの失敗5回/分と、実接続元ごとの全試行20回/分。最大256bucket・TTL付き、hash同時実行は2件までとする。超過は429で、永久ロックや外部CAPTCHAは使わない。接続元は実接続から取り、未検証のForwarded headerは使わない。password検証前に入力/試行/同時実行上限を適用する。

## 影響

ログイン画面1枚と小さいidentity module、DBのhash項目、実認証経路の試験が増える。sessionは再起動で失われる。公開TLS・本番の回復/多要素認証・認証基盤の提供までは達成していない。session回転/失効・失敗の一般化は[OWASP Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)と[Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)を根拠にする。総合Tier 1と人間の理解は別に確認する。
