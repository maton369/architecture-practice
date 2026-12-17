//! 認証済み操作主体。fieldと生成口を隠し、各moduleが有効性/roleを確認する。

use crate::Clock;
use lab_core::Error;
use std::sync::{
    Arc,
    atomic::{AtomicBool, Ordering},
};

/// sessionの生存状態は既に発行したActorにも共有し、logout後の再利用を防ぐ。
pub(crate) struct Grant {
    /// seedの所属に結び付けた店舗。HTTP入力から採らない。
    pub(crate) tenant: String,
    /// serverが検証したusername。passwordやsession IDではない。
    pub(crate) username: String,
    /// editorのときだけ更新を認可する。
    pub(crate) editor: bool,
    /// clockの秒で表す絶対期限。活動による無期限延長はしない。
    pub(crate) expires: u64,
    /// logout/rotationで共有Actorを一度に失効させる。
    pub(crate) active: AtomicBool,
}

/// 信頼済みActor。公開field/Default/Deserializeは提供しない。
///
/// ```compile_fail
/// let actor = lab_identity::Actor { tenant: "B".to_owned() };
/// ```
#[derive(Clone)]
pub struct Actor {
    /// 所属と失効を共有する。呼出元は変更できない。
    pub(crate) grant: Arc<Grant>,
    /// 現在時刻の関数。実行時はmonotonic clock、試験では注入する。
    pub(crate) clock: Clock,
}

impl Actor {
    /// 有効な主体からだけtenantを返し、SQLのWHEREへ使わせる。
    pub fn tenant(&self) -> Result<&str, Error> {
        self.require_read()?;
        Ok(&self.grant.tenant)
    }

    /// UIの合成利用者表示にだけ使う。認証情報は返さない。
    pub fn username(&self) -> Result<&str, Error> {
        self.require_read()?;
        Ok(&self.grant.username)
    }

    /// expired/revoked Actorは、取得時に認証成功していても拒否する。
    pub fn require_read(&self) -> Result<(), Error> {
        if !self.grant.active.load(Ordering::SeqCst) || (self.clock)() >= self.grant.expires {
            return Err(Error::Unauthorized);
        }
        Ok(())
    }

    /// 更新はeditorだけに許可し、viewerの状態変更をmodule境界で拒否する。
    pub fn require_edit(&self) -> Result<(), Error> {
        self.require_read()?;
        if !self.grant.editor {
            return Err(Error::Forbidden);
        }
        Ok(())
    }
}
