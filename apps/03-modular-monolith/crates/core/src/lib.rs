//! 共通の失敗契約と入力制約。HTTPやSQLの詳細と業務entityを共有しない。

/// 内部SQLや入力値を含まない失敗。HTTP statusへの変換はwebの責務とする。
#[derive(Debug, Clone, Copy, PartialEq, Eq, thiserror::Error)]
pub enum Error {
    /// 形・長さ・未知fieldなどが入力契約に合わない。
    #[error("入力を確認してください")]
    Invalid,
    /// sessionが無効で、利用者を認証できない。
    #[error("ログインしてください")]
    Unauthorized,
    /// 認証済みでもrole・membership・CSRFが操作を許可しない。
    #[error("この操作は許可されていません")]
    Forbidden,
    /// 自店舗から参照できない。別店舗での存在を明かさない。
    #[error("対象が見つかりません")]
    NotFound,
    /// version・在庫・状態・一意keyが現在の保存状態と競合する。
    #[error("保存状態が変わりました。確認してやり直してください")]
    Conflict,
    /// 有限の資源/試行上限へ達し、追加の処理を行わない。
    #[error("しばらく待ってからやり直してください")]
    Limited,
    /// 永続化/内部処理が失敗した。詳細を外へ漏らさない。
    #[error("処理を完了できませんでした")]
    Unavailable,
}

/// 日本語をbyte数で切らず、trim後のUnicode文字数と制御文字を検査する。
///
/// ```
/// assert_eq!(lab_core::bounded_text(" 商品 ", 10), Ok("商品".to_owned()));
/// ```
pub fn bounded_text(value: &str, maximum: usize) -> Result<String, Error> {
    let value = value.trim();
    if value.is_empty() || value.chars().count() > maximum || value.chars().any(char::is_control) {
        return Err(Error::Invalid);
    }
    Ok(value.to_owned())
}

/// 冪等key/SKUに使う固定ASCII集合を検証し、空や不透明なUnicodeを拒否する。
pub fn token(value: &str, maximum: usize) -> Result<(), Error> {
    if value.is_empty()
        || value.len() > maximum
        || !value
            .bytes()
            .all(|ch| ch.is_ascii_alphanumeric() || ch == b'-')
    {
        return Err(Error::Invalid);
    }
    Ok(())
}

/// 共通入力と失敗契約の試験。
#[cfg(test)]
mod tests;
