-- Part 8 additive schema. Existing subscription tables/routes/templates are untouched.
ALTER TABLE books ADD COLUMN isbn TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS ux_books_isbn ON books(isbn) WHERE isbn IS NOT NULL AND isbn <> '';
-- Reuse the existing Parts 1-7 book_categories and price_history tables.
INSERT OR IGNORE INTO book_categories(book_id,category_id)
SELECT b.id,c.id FROM books b JOIN categories c ON LOWER(TRIM(c.name))=LOWER(TRIM(b.category))
WHERE COALESCE(TRIM(b.category),'') <> '';

CREATE TABLE IF NOT EXISTS user_shelves (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 name TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(user_id,name)
);
CREATE TABLE IF NOT EXISTS shelf_books (
 shelf_id INTEGER NOT NULL REFERENCES user_shelves(id) ON DELETE CASCADE,
 book_id INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
 added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(shelf_id,book_id)
);
CREATE TABLE IF NOT EXISTS stock_notification_requests (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 book_id INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(user_id,book_id)
);
CREATE TABLE IF NOT EXISTS delivery_zones (
 first_digit TEXT PRIMARY KEY CHECK(length(first_digit)=1),
 delivery_days INTEGER NOT NULL CHECK(delivery_days BETWEEN 1 AND 30)
);
INSERT OR IGNORE INTO delivery_zones(first_digit,delivery_days) VALUES
('1',2),('2',3),('3',3),('4',4),('5',4),('6',5),('7',5),('8',6),('9',6),('0',4);

ALTER TABLE orders ADD COLUMN is_gift INTEGER NOT NULL DEFAULT 0;
ALTER TABLE orders ADD COLUMN gift_recipient TEXT;
ALTER TABLE orders ADD COLUMN invoice_number TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS ux_orders_invoice_number ON orders(invoice_number) WHERE invoice_number IS NOT NULL;

CREATE TABLE IF NOT EXISTS part8_book_requests (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 title TEXT NOT NULL,
 author TEXT NOT NULL,
 note TEXT,
 status TEXT NOT NULL DEFAULT 'Open' CHECK(status IN ('Open','Approved','Rejected')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 reviewed_at TEXT
);
CREATE INDEX IF NOT EXISTS ix_part8_book_requests_user_status ON part8_book_requests(user_id,status);

CREATE TABLE IF NOT EXISTS admin_activity_log (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 admin_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
 admin_name TEXT NOT NULL,
 action TEXT NOT NULL,
 details TEXT NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_admin_activity_created ON admin_activity_log(created_at DESC);
