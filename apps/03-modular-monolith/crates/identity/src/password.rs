//! passwordの実KDF。PHC解析・cost検査を先に行い、可変の過大memory割当てを拒否する。

use argon2::{
    Algorithm, Argon2, Params, PasswordHash, Version,
    password_hash::{PasswordHasher, PasswordVerifier},
};
use lab_core::Error;

/// OWASPのArgon2id最小構成に合わせ、生成と検証の資源上限を同じにする。
fn parameters() -> Result<Params, Error> {
    Params::new(19_456, 2, 1, Some(32)).map_err(|_| Error::Unavailable)
}

/// 切捨てやtrimで別passwordを同一扱いにせず、KDF前に入力を有限にする。
pub(super) fn validate(password: &str) -> Result<(), Error> {
    if password.is_empty() || password.len() > 512 || password.chars().count() > 128 {
        return Err(Error::Invalid);
    }
    Ok(())
}

/// 設定時はASVS 5.0.0-6.2.1の8文字以上を要求し、標準PHC形式だけを返す。
/// loginの短い誤入力はverifyで比較し、設定時の下限で存在を推測させない。
pub(super) fn hash(password: &str) -> Result<String, Error> {
    validate(password)?;
    if password.chars().count() < 8 {
        return Err(Error::Invalid);
    }
    let mut salt = [0u8; 16];
    getrandom::fill(&mut salt).map_err(|_| Error::Unavailable)?;
    let hasher = Argon2::new(Algorithm::Argon2id, Version::V0x13, parameters()?);
    let hash: PasswordHash = hasher
        .hash_password_with_salt(password.as_bytes(), &salt)
        .map_err(|_| Error::Unavailable)?;
    Ok(hash.to_string())
}

/// 保存側のparamsをverifierが使う仕様なので、algorithm/version/costを先に照合する。
pub(super) fn verify(password: &str, encoded: &str) -> Result<bool, Error> {
    validate(password)?;
    if encoded.len() > 128 {
        return Err(Error::Unavailable);
    }
    let parsed = PasswordHash::new(encoded).map_err(|_| Error::Unavailable)?;
    let actual = Params::try_from(&parsed).map_err(|_| Error::Unavailable)?;
    if parsed.algorithm.as_str() != "argon2id"
        || parsed.version != Some(19)
        || actual != parameters()?
        || parsed.salt.as_ref().is_none_or(|salt| salt.len() != 16)
        || parsed.hash.as_ref().is_none_or(|hash| hash.len() != 32)
    {
        return Err(Error::Unavailable);
    }
    let verifier = Argon2::new(Algorithm::Argon2id, Version::V0x13, parameters()?);
    Ok(verifier
        .verify_password(password.as_bytes(), &parsed)
        .is_ok())
}
