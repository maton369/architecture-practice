# ADR 0006: password hashをPHC stringで保存する

- 状態: accepted
- 日付: 2026-12-17

## 背景

承認済み設計はalgorithm/version/cost/salt/hashの保持を求める。RustCrypto Argon2 0.6ではPasswordHasher/PasswordVerifierとPHC形式が用意されている。原始暗号・独自検証方式は実装しない。

## 検討した選択肢

- 個別column: 各値を見やすくできるが、salt/hashの再構築と検証の組立てが増える。
- PHC string: ライブラリ標準形式で全情報を一体化し、既存の検証APIを使える。

## 決定

identity_users.password_hashへPHC stringを保存する。NULLは初回初期化前を表し、ログインできない。KDFはArgon2id v19、m=19456 KiB、t=2、p=1、CSPRNG salt 16byte、出力32byteに固定する。保存されたparamsを解析し、この固定条件と一致しない値はhash検証前に拒否する。ライブラリのverifierは保存値のparamsを利用するため、instanceの初期paramsだけでは資源上限を保証できない。

初回passwordは対話入力から受け取り、ソース・引数・環境変数・成果物へ平文を残さない。演習のinspect/schema表示でもhashの値は出さない。DB schemaは未配布・未稼働の初期migrationで、この形式を定義する。

## 影響

designの個別BLOB column表記をPHC形式へ置き換える。保持情報・cost・saltの要求は維持する。NULL/不正形式/過大costと、未知利用者のdummy検証を実KDF試験で確かめる。一般の登録・password reset・暗号方式移行機能は追加しない。

参考: [RustCrypto Argon2 0.6](https://docs.rs/argon2/0.6.0/argon2/)、[PasswordHash](https://docs.rs/argon2/0.6.0/argon2/struct.PasswordHash.html)。確認日2026-12-17。

2026-12-17監査追記: 設定時はASVS v5.0.0-6.2.1を根拠に8 Unicode文字以上とする。照合時は短い誤passwordも通常の不一致として扱う。最大128文字/512byte、無変換の契約は維持する。
