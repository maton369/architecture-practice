//! 外部form/queryの閉じた契約。未知field・不正UTF8・SQL識別子入力を拒否する。

use lab_core::Error;
use serde::Deserialize;

/// 共通構造でも、実際に受理するfieldは操作ごとのallowlistへ限定する。
#[derive(Default, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub(super) struct Input {
    /// 成功通知は固定enum相当の値だけで、認可や保存状態に使わない。
    pub(super) notice: String,
    /// formとsessionを結び付けるtoken。ログへ出さない。
    pub(super) csrf: String,
    /// ログイン名。身元はDBで検証する。
    pub(super) username: String,
    /// 検証用平文。Debug/反射/永続化を禁止する。
    pub(super) password: String,
    /// 自originの一覧条件だけを復元する。
    pub(super) return_query: String,
    /// 登録時だけ入力できるSKU。
    pub(super) sku: String,
    /// 商品名。
    pub(super) name: String,
    /// 商品分類。
    pub(super) category: String,
    /// 整数円の文字入力。
    pub(super) price: String,
    /// 在庫/注文の数量。
    pub(super) quantity: String,
    /// 変更対象の期待version。
    pub(super) version: String,
    /// 注文する自店舗商品ID。
    pub(super) product_id: String,
    /// 提示された商品version。
    pub(super) product_version: String,
    /// 冪等注文key。
    pub(super) key: String,
    /// products/ordersの画面選択。
    pub(super) view: String,
    /// 名前の部分一致。
    pub(super) q: String,
    /// 在庫状態filter。
    pub(super) availability: String,
    /// 販売停止filter。
    pub(super) archived: String,
    /// 固定集合の並び順。
    pub(super) sort: String,
    /// 注文状態filter。
    pub(super) state: String,
    /// 非表示履歴も含む指定。
    pub(super) hidden: String,
    /// 1〜1000のpage。
    pub(super) page: String,
    /// 1〜50のpage size。
    pub(super) size: String,
}

/// percent decode前後のUTF8を検証し、serde_urlencodedのlossy変換へ依存しない。
fn decoded(value: &str) -> Result<String, Error> {
    let mut bytes = value.bytes();
    let mut result = Vec::new();
    while let Some(byte) = bytes.next() {
        match byte {
            b'+' => result.push(b' '),
            b'%' => {
                let high = bytes
                    .next()
                    .and_then(|value| (value as char).to_digit(16))
                    .ok_or(Error::Invalid)?;
                let low = bytes
                    .next()
                    .and_then(|value| (value as char).to_digit(16))
                    .ok_or(Error::Invalid)?;
                result.push((high * 16 + low) as u8);
            }
            _ => result.push(byte),
        }
    }
    String::from_utf8(result).map_err(|_| Error::Invalid)
}

/// duplicate/未知fieldをdecode後のkeyで拒否してからtyped入力へ変換する。
pub(super) fn parse(raw: &str, allowed: &[&str]) -> Result<Input, Error> {
    let mut keys = std::collections::HashSet::new();
    for pair in raw.split('&').filter(|part| !part.is_empty()) {
        let (key, value) = pair.split_once('=').unwrap_or((pair, ""));
        let key = decoded(key)?;
        decoded(value)?;
        if !allowed.contains(&key.as_str()) || !keys.insert(key) {
            return Err(Error::Invalid);
        }
    }
    serde_urlencoded::from_str(raw).map_err(|_| Error::Invalid)
}

/// 数値の空/負/過大入力を操作別の範囲へ変換する。
pub(super) fn integer(value: &str) -> Result<i64, Error> {
    value.parse().map_err(|_| Error::Invalid)
}

/// 空なら明示した既定を採り、入力済みの不明値は検証側へ渡す。
pub(super) fn default(value: String, fallback: &str) -> String {
    if value.is_empty() {
        fallback.to_owned()
    } else {
        value
    }
}
