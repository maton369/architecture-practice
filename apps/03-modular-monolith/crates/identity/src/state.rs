//! 上限付きsessionと試行回数。lockをKDF/DBやawait越しに保持しない。

use crate::{Proof, Session, actor::Grant, random_token};
use lab_core::Error;
use std::{
    collections::HashMap,
    sync::{Arc, atomic::Ordering},
};
use subtle::ConstantTimeEq;

/// secret値をDebugやAPI responseへ自動変換させないserver-side session。
pub(super) struct Entry {
    /// form用のCSRF。CookieのIDとは異なる乱数。
    csrf: String,
    /// 未認証sessionはNone。認証後の情報はopaque Actorだけへ渡す。
    pub(super) grant: Option<Arc<Grant>>,
    /// 最大30分で必ず失効する。
    expires: u64,
}

/// 時間窓内の試行回数。keyは有限長、最大256bucketに制限する。
struct Bucket {
    /// window開始秒。sleepではなく注入clockで試験できる。
    started: u64,
    /// 許可前に計上して同時要求のすり抜けを防ぐ。
    count: usize,
}

/// Auth一個に属する状態。restartで永続化せず全sessionを失効させる。
#[derive(Default)]
pub(super) struct Registry {
    /// opaqueなrandom IDからsessionへ引く。最大128件。
    sessions: HashMap<String, Entry>,
    /// IP総数とusername失敗数を別keyで数える。
    rates: HashMap<String, Bucket>,
}

impl Registry {
    /// 期限切れsessionを消す前に既存Actorも失効させる。
    pub(super) fn prune(&mut self, now: u64) {
        self.sessions.retain(|_, entry| {
            if now < entry.expires {
                return true;
            }
            if let Some(grant) = &entry.grant {
                grant.active.store(false, Ordering::SeqCst);
            }
            false
        });
        self.rates
            .retain(|_, bucket| now.saturating_sub(bucket.started) < 60);
    }

    /// 容量を先に確認し、既存sessionを黙って追い出さず429にする。
    pub(super) fn create(&mut self, now: u64, grant: Option<Arc<Grant>>) -> Result<Session, Error> {
        self.prune(now);
        if self.sessions.len() >= 128 {
            return Err(Error::Limited);
        }
        let id = random_token()?;
        let csrf = random_token()?;
        if self.sessions.contains_key(&id) {
            return Err(Error::Unavailable);
        }
        self.sessions.insert(
            id.clone(),
            Entry {
                csrf: csrf.clone(),
                grant,
                expires: now + 1800,
            },
        );
        Ok(Session { id, csrf })
    }

    /// 期限も確認するので、CSRF一致だけで期限切れsessionを復活させない。
    pub(super) fn get(&self, id: &str, now: u64) -> Result<&Entry, Error> {
        self.sessions
            .get(id)
            .filter(|entry| now < entry.expires)
            .ok_or(Error::Unauthorized)
    }

    /// 長さを制限した同じ形式のtokenだけを定数時間比較する。
    pub(super) fn csrf(&self, proof: &Proof<'_>, now: u64) -> Result<(), Error> {
        let entry = self.get(proof.id, now)?;
        if proof.csrf.len() != 64 || !bool::from(entry.csrf.as_bytes().ct_eq(proof.csrf.as_bytes()))
        {
            return Err(Error::Forbidden);
        }
        Ok(())
    }

    /// GETで既存sessionを再利用し、再読込ごとに新しいsessionを消費しない。
    pub(super) fn view(&self, id: &str, now: u64) -> Result<Session, Error> {
        let entry = self.get(id, now)?;
        Ok(Session {
            id: id.to_owned(),
            csrf: entry.csrf.clone(),
        })
    }

    /// login/logoutで旧sessionと発行済みActorを失効させる。
    pub(super) fn revoke(&mut self, id: &str) {
        if let Some(entry) = self.sessions.remove(id)
            && let Some(grant) = entry.grant
        {
            grant.active.store(false, Ordering::SeqCst);
        }
    }

    /// IPは総試行20/min、usernameは成功時解除する5/min。未知利用者も同じに扱う。
    pub(super) fn admit(&mut self, username: &str, ip: &str, now: u64) -> Result<(), Error> {
        self.prune(now);
        self.increment(format!("ip:{ip}"), 20, now)?;
        self.increment(format!("user:{username}"), 5, now)
    }

    /// 新規key用memoryを先に制限し、拒否後にKDFを始めない。
    fn increment(&mut self, key: String, limit: usize, now: u64) -> Result<(), Error> {
        if !self.rates.contains_key(&key) && self.rates.len() >= 256 {
            return Err(Error::Limited);
        }
        let bucket = self.rates.entry(key).or_insert(Bucket {
            started: now,
            count: 0,
        });
        if bucket.count >= limit {
            return Err(Error::Limited);
        }
        bucket.count += 1;
        Ok(())
    }

    /// password成功時にはusernameの失敗枠だけを解除し、IP総試行は残す。
    pub(super) fn succeeded(&mut self, username: &str) {
        self.rates.remove(&format!("user:{username}"));
    }
}
