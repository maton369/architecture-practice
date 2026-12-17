//! identityが所有する固定SQL。業務tableやHTTP由来のtenantを参照しない。

use lab_core::Error;
use lab_db::Database;
use rusqlite::OptionalExtension;

/// DBで検証した所属とPHC値。Debug/Serializeを提供しない。
pub(super) struct Account {
    /// usernameは実seedと一致した値だけを採る。
    pub(super) username: String,
    /// membershipが指定するtenant。
    pub(super) tenant: String,
    /// membershipのrole。未知のroleは拒否する。
    pub(super) role: String,
    /// NULLは初回初期化前。dummyを検証して401にする。
    pub(super) hash: Option<String>,
}

/// auth専用の接続で自分のtableだけを照会し、未知利用者はNoneで返す。
pub(super) fn find(db: &Database, username: &str) -> Result<Option<Account>, Error> {
    db.connect()?.query_row("SELECT u.username,m.tenant_id,m.role,u.password_hash FROM identity_users u JOIN identity_memberships m ON m.username=u.username WHERE u.username=?1", [username], |row| Ok(Account { username: row.get(0)?, tenant: row.get(1)?, role: row.get(2)?, hash: row.get(3)? })).optional().map_err(|_| Error::Unavailable)
}

/// 対話初期化/試験で実seed利用者だけを更新し、任意の新規accountを作らない。
pub(super) fn save(db: &Database, username: &str, encoded: &str) -> Result<(), Error> {
    let changed = db
        .connect()?
        .execute(
            "UPDATE identity_users SET password_hash=?1 WHERE username=?2",
            (encoded, username),
        )
        .map_err(|_| Error::Unavailable)?;
    if changed != 1 {
        return Err(Error::NotFound);
    }
    Ok(())
}
