//! 実Argon2idのsalt・cost・入力長と未知利用者用hashを検証する。

use crate::password::{hash, verify};
use lab_core::Error;

/// 同じpasswordにも異なるsaltを使い、正誤と空白を実KDFで判定する。
#[test]
fn hashes_with_unique_salts_and_preserves_password() -> Result<(), Error> {
    let first = hash(" 合成password ")?;
    let second = hash(" 合成password ")?;
    assert_ne!(first, second);
    assert!(first.starts_with("$argon2id$v=19$m=19456,t=2,p=1$"));
    assert_eq!(verify(" 合成password ", &first), Ok(true));
    assert_eq!(verify("合成password", &first), Ok(false));
    Ok(())
}

/// 保存hashが破損/過大costでも、危険なmemory割当てを始めない。
#[test]
fn refuses_unbounded_or_malformed_saved_hashes() -> Result<(), Error> {
    let valid = hash("synthetic-password")?;
    for candidate in [
        "broken".to_owned(),
        valid.replace("m=19456", "m=999999999"),
        valid.replace("argon2id", "argon2i"),
    ] {
        assert_eq!(
            verify("synthetic-password", &candidate),
            Err(Error::Unavailable)
        );
    }
    Ok(())
}

/// passwordをtrim/切捨てせず、Unicode文字数とbyte長の両上限を守る。
#[test]
fn rejects_password_limits_before_hashing() {
    for password in [
        String::new(),
        "a".repeat(7),
        "🦀".repeat(7),
        "a".repeat(129),
        "🦀".repeat(129),
    ] {
        assert_eq!(hash(&password), Err(Error::Invalid));
    }
}

/// 設定時の下限はbyte数でなくUnicode文字数とし、loginの誤入力を別扱いにしない。
#[test]
fn accepts_eight_unicode_characters_and_verifies_short_mistakes() -> Result<(), Error> {
    let password = "🦀".repeat(8);
    let encoded = hash(&password)?;
    assert_eq!(verify(&password, &encoded), Ok(true));
    assert_eq!(verify("short", &encoded), Ok(false));
    Ok(())
}

/// 上限内の補助平面文字を切らず、そのまま同じhash検証へ通せる。
#[test]
fn accepts_maximum_unicode_password() -> Result<(), Error> {
    let password = "🦀".repeat(128);
    let encoded = hash(&password)?;
    assert_eq!(verify(&password, &encoded), Ok(true));
    Ok(())
}
