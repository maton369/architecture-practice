//! HTTPへ返す共通の失敗と入力契約の拒否側を検査する。

use super::{Error, bounded_text, token};

/// 空/制御文字/上限超過を拒否し、trim後のUnicode文字数を数える。
#[test]
fn validates_text_without_byte_count_assumptions() {
    let cases = [
        ("文字数上限", "名前", true),
        ("前後の空白", "  名前  ", true),
        ("空文字", "", false),
        ("空白だけ", "   ", false),
        ("制御文字", "名\n前", false),
        ("文字数超過", "三文字", false),
    ];
    for (case, value, valid) in cases {
        assert_eq!(bounded_text(value, 2).is_ok(), valid, "{case}");
    }
    assert_eq!(bounded_text(" 名 ", 2), Ok("名".to_owned()));
}

/// key/SKUはSQLやURLに似た記号、Unicode、空を許可しない。
#[test]
fn validates_ascii_tokens_and_safe_errors() {
    for value in ["", "a_b", "a'b", "店舗", "a b"] {
        assert_eq!(token(value, 20), Err(Error::Invalid));
    }
    assert_eq!(token("Book-1", 20), Ok(()));
    assert_eq!(Error::Unavailable.to_string(), "処理を完了できませんでした");
}
