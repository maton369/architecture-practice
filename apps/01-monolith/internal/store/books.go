package store

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
)

/*
このファイルは蔵書 CRUD の SQL をまとめ、library/books.go から呼ばれる。

蔵書そのものは利用者間で共有する。一覧・詳細へ返す貸出中フラグは全体の状態だが、MyLoanID は
要求した member_id に一致する貸出だけに限定し、他人の貸出の操作 URL を組み立てられないようにする。

書込は呼出元の transaction 内で実行し、ここでは commit しない。入力値は SQL の値として渡す。
削除の不成立は「履歴がある」と「蔵書がない」を区別して返し、library と web が業務応答へ変換する。
*/

// ErrBookReferenced は貸出履歴のある蔵書を削除できないことを表す。
var ErrBookReferenced = errors.New("book has loan history")

// bookSelect は蔵書の共有状態と、指定利用者本人の貸出 ID を取得する。
const bookSelect = `SELECT b.id,b.title,b.author,
 EXISTS(SELECT 1 FROM loans l WHERE l.book_id=b.id AND l.returned_at IS NULL),
 COALESCE((SELECT l.id FROM loans l WHERE l.book_id=b.id AND l.returned_at IS NULL AND l.member_id=?),'')
 FROM books b`

// Book は蔵書情報と、指定利用者本人の貸出 ID を返す。
//
// 見つからなければ ErrNotFound。MyLoanID が空でも、他人が借りていれば IsBorrowed は true になる。
func (s *Store) Book(ctx context.Context, id int64, memberID string) (Book, error) {
	var book Book
	err := s.db.QueryRowContext(ctx, bookSelect+" WHERE b.id=?", memberID, id).
		Scan(&book.ID, &book.Title, &book.Author, &book.IsBorrowed, &book.MyLoanID)
	if errors.Is(err, sql.ErrNoRows) {
		return Book{}, ErrNotFound
	}
	if err != nil {
		return Book{}, fmt.Errorf("read book: %w", err)
	}
	return book, nil
}

// InsertBook は呼び出し側のトランザクションで蔵書を追加し、採番された ID を返す。
//
// 値の検証は library が済ませる。ここで返す ID はまだ未確定で、commit するまでは外部へ成功を返さない。
func (s *Store) InsertBook(ctx context.Context, tx *sql.Tx, book Book) (int64, error) {
	var id int64
	if err := tx.QueryRowContext(ctx, "INSERT INTO books(title,author) VALUES(?,?) RETURNING id", book.Title, book.Author).Scan(&id); err != nil {
		return 0, fmt.Errorf("insert book: %w", err)
	}
	return id, nil
}

// UpdateBook は呼び出し側のトランザクションで蔵書の編集可能項目を更新する。
func (s *Store) UpdateBook(ctx context.Context, tx *sql.Tx, book Book) error {
	var id int64
	err := tx.QueryRowContext(ctx, "UPDATE books SET title=?,author=? WHERE id=? RETURNING id", book.Title, book.Author, book.ID).Scan(&id)
	if errors.Is(err, sql.ErrNoRows) {
		return ErrNotFound
	}
	if err != nil {
		return fmt.Errorf("update book: %w", err)
	}
	return nil
}

// DeleteBook は貸出行を連鎖削除せず、履歴のない蔵書だけを削除する。
//
// 返却済みも履歴として保持するため、貸出中・返却済みのどちらも条件付き DELETE を拒否する。
// 判定は呼び出し元のトランザクション内で行う。
func (s *Store) DeleteBook(ctx context.Context, tx *sql.Tx, id int64) error {
	var deletedID int64
	err := tx.QueryRowContext(ctx, `DELETE FROM books WHERE id=?
 AND NOT EXISTS(SELECT 1 FROM loans WHERE book_id=books.id) RETURNING id`, id).Scan(&deletedID)
	if err == nil {
		return nil
	}
	if !errors.Is(err, sql.ErrNoRows) {
		return fmt.Errorf("delete book: %w", err)
	}
	var exists bool
	if err := tx.QueryRowContext(ctx, "SELECT EXISTS(SELECT 1 FROM books WHERE id=?)", id).Scan(&exists); err != nil {
		return fmt.Errorf("check book after delete refusal: %w", err)
	}
	if exists {
		return ErrBookReferenced
	}
	return ErrNotFound
}
