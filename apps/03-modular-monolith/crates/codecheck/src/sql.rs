//! 固定SQLのtable所有者を検査する小さいlexer。完全なSQL parserとは扱わない。

/// この教材の固定SQL subsetでFROM/JOIN/UPDATE/INTOの宛先を照合する。
pub(super) fn check_sql(owner: &str, sql: &str) -> Vec<String> {
    if owner == "db" || owner == "codecheck" {
        return Vec::new();
    }
    let words = words(sql);
    let Some(first) = words.first() else {
        return Vec::new();
    };
    if ![
        "select",
        "with",
        "update",
        "insert",
        "delete",
        "replace",
        "create",
        "pragma",
        "commit",
        "rollback",
        "begin",
        "savepoint",
        "release",
        "end",
    ]
    .contains(&first.as_str())
    {
        return Vec::new();
    }
    if ["commit", "rollback", "begin", "savepoint", "release", "end"].contains(&first.as_str()) {
        return vec!["Only uow may control transactions".to_owned()];
    }
    let allowed: &[&str] = match owner {
        "catalog" => &["catalog_products"],
        "inventory" => &["inventory_stock"],
        "orders" => &["orders"],
        "identity" => &["identity_users", "identity_memberships"],
        _ => &[],
    };
    let mut problems = Vec::new();
    if allowed.is_empty() || ["with", "create", "pragma"].contains(&first.as_str()) {
        problems.push("SQL outside owning store or unsupported SQL subset".to_owned());
    }
    for pair in words.windows(2) {
        if ["from", "join", "update", "into"].contains(&pair[0].as_str())
            && !allowed.contains(&pair[1].as_str())
        {
            problems.push(format!("Foreign table in {owner}: {}", pair[1]));
        }
    }
    problems
}

/// SQL値の引用とcommentを飛ばし、引用identifierは比較できるtokenへ戻す。
fn words(sql: &str) -> Vec<String> {
    let mut chars = sql.chars().peekable();
    let mut words = Vec::new();
    while let Some(ch) = chars.next() {
        if ch == '-' && chars.peek() == Some(&'-') {
            for next in chars.by_ref() {
                if next == '\n' {
                    break;
                }
            }
        } else if ch == '/' && chars.peek() == Some(&'*') {
            chars.next();
            while let Some(next) = chars.next() {
                if next == '*' && chars.peek() == Some(&'/') {
                    chars.next();
                    break;
                }
            }
        } else if ch == '\'' {
            skip_string(&mut chars);
        } else if ['"', '`', '['].contains(&ch) {
            let end = if ch == '[' { ']' } else { ch };
            let word: String = chars.by_ref().take_while(|next| *next != end).collect();
            words.push(word.to_ascii_lowercase());
        } else if ch.is_ascii_alphanumeric() || ch == '_' {
            let mut word = ch.to_string();
            while chars
                .peek()
                .is_some_and(|next| next.is_ascii_alphanumeric() || *next == '_' || *next == '.')
            {
                if let Some(next) = chars.next() {
                    word.push(next);
                }
            }
            words.push(word.to_ascii_lowercase());
        }
    }
    words
}

/// SQLのエスケープされた二重single quoteを値として消費する。
fn skip_string(chars: &mut std::iter::Peekable<std::str::Chars<'_>>) {
    while let Some(ch) = chars.next() {
        if ch == '\'' {
            if chars.peek() != Some(&'\'') {
                break;
            }
            chars.next();
        }
    }
}
