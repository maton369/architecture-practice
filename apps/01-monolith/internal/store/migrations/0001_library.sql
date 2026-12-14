CREATE TABLE books (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    author TEXT NOT NULL
);
CREATE TABLE loans (
    id TEXT PRIMARY KEY,
    book_id INTEGER NOT NULL REFERENCES books(id),
    member_id TEXT NOT NULL CHECK (member_id IN ('alice', 'bob')),
    borrowed_at TEXT NOT NULL,
    returned_at TEXT,
    CHECK (returned_at IS NULL OR returned_at >= borrowed_at)
);
CREATE UNIQUE INDEX one_active_loan_per_book ON loans(book_id) WHERE returned_at IS NULL;
CREATE INDEX loans_by_member ON loans(member_id, borrowed_at);
INSERT INTO books(id, title, author) VALUES
    (1, '小さな図書館の設計', '架空 著者A'),
    (2, 'トランザクションを歩く', '架空 著者B'),
    (3, 'コードから読む依存関係', '架空 著者C');
