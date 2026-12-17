//! 開発専用AST検査の入口。named宣言・SQL・crate依存の境界を実ソースで確かめる。

use std::{env, error::Error, fs, path::Path, process::ExitCode};

use syn::{Attribute, visit::Visit};

/// SQL所有権のlexerは構文の検査と分離する。
mod sql;
use sql::check_sql;

/// sourceを解析し、公開範囲だけでは検査できない説明と禁止経路を報告する。
fn check_source(owner: &str, source: &str) -> Result<Vec<String>, syn::Error> {
    let file = syn::parse_file(source)?;
    let mut checker = Checker {
        owner,
        problems: Vec::new(),
    };
    checker.require_docs("module overview", &file.attrs);
    checker.visit_file(&file);
    Ok(checker.problems)
}

/// 所有moduleの文脈を保持し、文字列内の例をRust構文と混同しない。
struct Checker<'a> {
    /// Cargoのcrate名から決まる所有者。利用者入力ではない。
    owner: &'a str,
    /// 固定の検査message。コードや秘密値そのものを出力しない。
    problems: Vec<String>,
}

impl Checker<'_> {
    /// 空のdoc属性や英語だけの言換えを通さず、日本語説明の存在を確かめる。
    fn require_docs(&mut self, name: &str, attrs: &[Attribute]) {
        let documented = attrs.iter().any(|attr| {
            let syn::Meta::NameValue(meta) = &attr.meta else {
                return false;
            };
            let syn::Expr::Lit(lit) = &meta.value else {
                return false;
            };
            let syn::Lit::Str(value) = &lit.lit else {
                return false;
            };
            attr.path().is_ident("doc")
                && value
                    .value()
                    .chars()
                    .any(|ch| ('\u{3040}'..='\u{9fff}').contains(&ch))
        });
        if !documented {
            self.problems
                .push(format!("Japanese Rustdoc missing: {name}"));
        }
    }

    /// 業務crateの直接依存とHTTPからのraw SQL利用を拒否する。
    fn check_root(&mut self, root: &str) {
        let business = ["catalog", "inventory", "orders"];
        let other_business = business
            .iter()
            .any(|name| root == format!("lab_{name}") && *name != self.owner);
        if (business.contains(&self.owner) && other_business)
            || (self.owner == "web" && root == "rusqlite")
        {
            self.problems
                .push(format!("Forbidden dependency in {}: {root}", self.owner));
        }
    }
}

impl<'ast> Visit<'ast> for Checker<'_> {
    /// 関数/test/helperを含むnamed宣言の説明を検査する。
    fn visit_item_fn(&mut self, item: &'ast syn::ItemFn) {
        self.require_docs(&item.sig.ident.to_string(), &item.attrs);
        syn::visit::visit_item_fn(self, item);
    }
    /// 型が持つ不変条件の説明を検査する。
    fn visit_item_struct(&mut self, item: &'ast syn::ItemStruct) {
        self.require_docs(&item.ident.to_string(), &item.attrs);
        syn::visit::visit_item_struct(self, item);
    }
    /// enumと各状態の意味を説明対象にする。
    fn visit_item_enum(&mut self, item: &'ast syn::ItemEnum) {
        self.require_docs(&item.ident.to_string(), &item.attrs);
        syn::visit::visit_item_enum(self, item);
    }
    /// moduleは内部でも役割と経路を必要とする。
    fn visit_item_mod(&mut self, item: &'ast syn::ItemMod) {
        self.require_docs(&item.ident.to_string(), &item.attrs);
        syn::visit::visit_item_mod(self, item);
    }
    /// 定数の上限や安全性の根拠を説明対象にする。
    fn visit_item_const(&mut self, item: &'ast syn::ItemConst) {
        self.require_docs(&item.ident.to_string(), &item.attrs);
        syn::visit::visit_item_const(self, item);
    }
    /// グローバル状態の副作用を説明対象にする。
    fn visit_item_static(&mut self, item: &'ast syn::ItemStatic) {
        self.require_docs(&item.ident.to_string(), &item.attrs);
        syn::visit::visit_item_static(self, item);
    }
    /// 型aliasでも契約を省略しない。
    fn visit_item_type(&mut self, item: &'ast syn::ItemType) {
        self.require_docs(&item.ident.to_string(), &item.attrs);
        syn::visit::visit_item_type(self, item);
    }
    /// traitは呼出元と実装側の契約を説明する。
    fn visit_item_trait(&mut self, item: &'ast syn::ItemTrait) {
        self.require_docs(&item.ident.to_string(), &item.attrs);
        syn::visit::visit_item_trait(self, item);
    }
    /// methodの説明は型全体の説明と区別する。
    fn visit_impl_item_fn(&mut self, item: &'ast syn::ImplItemFn) {
        self.require_docs(&item.sig.ident.to_string(), &item.attrs);
        syn::visit::visit_impl_item_fn(self, item);
    }
    /// traitの実装義務と失敗契約を説明対象にする。
    fn visit_trait_item_fn(&mut self, item: &'ast syn::TraitItemFn) {
        self.require_docs(&item.sig.ident.to_string(), &item.attrs);
        syn::visit::visit_trait_item_fn(self, item);
    }
    /// named fieldはprivateでも意味と秘匿範囲を説明する。
    fn visit_field(&mut self, item: &'ast syn::Field) {
        if let Some(name) = &item.ident {
            self.require_docs(&name.to_string(), &item.attrs);
        }
        syn::visit::visit_field(self, item);
    }
    /// enum variantの状態や失敗の意味を説明対象にする。
    fn visit_variant(&mut self, item: &'ast syn::Variant) {
        self.require_docs(&item.ident.to_string(), &item.attrs);
        syn::visit::visit_variant(self, item);
    }
    /// allow/expectで警告を無効化し、規約を迂回する変更を拒否する。
    fn visit_attribute(&mut self, item: &'ast Attribute) {
        if item.path().is_ident("allow") || item.path().is_ident("expect") {
            self.problems
                .push("Lint suppression is forbidden".to_owned());
        }
        if !item.path().is_ident("doc") {
            syn::visit::visit_attribute(self, item);
        }
    }
    /// 公開Apiへの束縛はapplicationのuowだけへ限定する。
    fn visit_expr_call(&mut self, item: &'ast syn::ExprCall) {
        if let syn::Expr::Path(path) = item.func.as_ref()
            && path
                .path
                .segments
                .last()
                .is_some_and(|segment| segment.ident == "bind")
            && ["application", "catalog", "inventory", "orders"].contains(&self.owner)
        {
            self.problems
                .push("Only uow may bind module APIs".to_owned());
        }
        syn::visit::visit_expr_call(self, item);
    }

    /// 完全修飾pathによる禁止importの回避も検査する。
    fn visit_path(&mut self, item: &'ast syn::Path) {
        if let Some(root) = item.segments.first() {
            self.check_root(&root.ident.to_string());
        }
        syn::visit::visit_path(self, item);
    }
    /// useのaliasとgroupもASTを辿るので単純な文字列検索に依存しない。
    fn visit_use_path(&mut self, item: &'ast syn::UsePath) {
        self.check_root(&item.ident.to_string());
        syn::visit::visit_use_path(self, item);
    }
    /// 固定SQL literalの参照先をtable所有者と照合する。
    fn visit_lit_str(&mut self, item: &'ast syn::LitStr) {
        self.problems.extend(check_sql(self.owner, &item.value()));
        syn::visit::visit_lit_str(self, item);
    }

    /// application/HTTPに任意SQL実行口を設ける変更を拒否する。
    fn visit_expr_method_call(&mut self, item: &'ast syn::ExprMethodCall) {
        let sql_methods = [
            "execute",
            "execute_batch",
            "prepare",
            "prepare_cached",
            "query_row",
            "query_map",
        ];
        if ["web", "application"].contains(&self.owner)
            && sql_methods.contains(&item.method.to_string().as_str())
        {
            self.problems
                .push("Raw SQL outside its owning store".to_owned());
        }
        let method = item.method.to_string();
        if ["commit", "rollback"].contains(&method.as_str()) && !["db", "uow"].contains(&self.owner)
        {
            self.problems
                .push("Only uow may commit business transactions".to_owned());
        }
        if ["catalog", "inventory", "orders", "identity"].contains(&self.owner)
            && [
                "execute",
                "execute_batch",
                "prepare",
                "prepare_cached",
                "query_row",
            ]
            .contains(&method.as_str())
            && !matches!(
                item.args.first(),
                Some(syn::Expr::Lit(syn::ExprLit {
                    lit: syn::Lit::Str(_),
                    ..
                }))
            )
        {
            self.problems
                .push("Owning stores must use fixed SQL literals".to_owned());
        }
        syn::visit::visit_expr_method_call(self, item);
    }
}

/// 所有crateのsourceだけを再帰し、targetや外部依存の生成物を解析しない。
fn check_directory(path: &Path, owner: &str) -> Result<Vec<String>, Box<dyn Error>> {
    let mut problems = Vec::new();
    for entry in fs::read_dir(path)? {
        let path = entry?.path();
        if path.is_dir() {
            problems.extend(check_directory(&path, owner)?);
        } else if path.extension().is_some_and(|value| value == "rs") {
            let owner = if owner == "application"
                && path.file_name().is_some_and(|name| name == "uow.rs")
            {
                "uow"
            } else {
                owner
            };
            problems.extend(
                check_source(owner, &fs::read_to_string(&path)?)?
                    .into_iter()
                    .map(|message| format!("{}: {message}", path.display())),
            );
        }
    }
    Ok(problems)
}

/// 失敗時は非zeroを返し、検査不足を成功messageで覆わない。
fn run() -> Result<(), Box<dyn Error>> {
    let root = env::args().nth(1).unwrap_or_else(|| ".".to_owned());
    let mut problems = Vec::new();
    for entry in fs::read_dir(Path::new(&root).join("crates"))? {
        let path = entry?.path();
        let name = path
            .file_name()
            .and_then(|value| value.to_str())
            .ok_or("Invalid crate path")?;
        for directory in ["src", "benches", "tests", "examples"] {
            let directory = path.join(directory);
            if directory.exists() {
                problems.extend(check_directory(&directory, name)?);
            }
        }
    }
    for problem in &problems {
        eprintln!("{problem}");
    }
    if !problems.is_empty() {
        return Err("Source contracts failed".into());
    }
    Ok(())
}

/// Cargo/CIが判定できるexit codeへ検査結果を変換する。
fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("codecheck: {error}");
            ExitCode::FAILURE
        }
    }
}

/// 規約の拒否側と通常コードのfixture。
#[cfg(test)]
mod tests;
