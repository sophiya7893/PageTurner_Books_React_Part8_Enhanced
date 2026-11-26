-- PageTurner Books - Part 5 Steps 61-77
-- All money values are INTEGER paise. Secrets/codes are stored only as hashes.
ALTER TABLE books ADD COLUMN version INTEGER NOT NULL DEFAULT 1;
ALTER TABLE admin_log ADD COLUMN previous_hash TEXT;
ALTER TABLE admin_log ADD COLUMN row_hash TEXT;
ALTER TABLE order_items ADD COLUMN pricing_adjustment_paise INTEGER NOT NULL DEFAULT 0;
ALTER TABLE order_items ADD COLUMN pricing_rules_text TEXT NOT NULL DEFAULT '';
ALTER TABLE orders ADD COLUMN gift_card_paise INTEGER NOT NULL DEFAULT 0;
ALTER TABLE orders ADD COLUMN backorder INTEGER NOT NULL DEFAULT 0 CHECK(backorder IN (0,1));

CREATE TABLE IF NOT EXISTS checkout_tokens (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, token_hash TEXT NOT NULL UNIQUE,
 order_id INTEGER UNIQUE, used_at TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE, FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_checkout_tokens_user ON checkout_tokens(user_id, created_at DESC);

CREATE TABLE IF NOT EXISTS pricing_rules (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 type TEXT NOT NULL CHECK(type IN ('buy_x_get_y','category_percent')),
 book_or_category TEXT NOT NULL, value TEXT NOT NULL, priority INTEGER NOT NULL DEFAULT 100,
 active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)), created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_pricing_rules_priority ON pricing_rules(active, priority, id);

CREATE TABLE IF NOT EXISTS gift_cards (
 id INTEGER PRIMARY KEY AUTOINCREMENT, code_hash TEXT NOT NULL UNIQUE, purchaser_user_id INTEGER,
 initial_paise INTEGER NOT NULL CHECK(initial_paise > 0), expires_at TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(purchaser_user_id) REFERENCES users(id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS gift_card_ledger (
 id INTEGER PRIMARY KEY AUTOINCREMENT, gift_card_id INTEGER NOT NULL, order_id INTEGER,
 amount_paise INTEGER NOT NULL, reason TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 FOREIGN KEY(gift_card_id) REFERENCES gift_cards(id) ON DELETE CASCADE, FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE SET NULL
);
CREATE INDEX IF NOT EXISTS idx_gift_card_ledger_card ON gift_card_ledger(gift_card_id, id);

CREATE TABLE IF NOT EXISTS backorders (
 id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL, book_id INTEGER NOT NULL, quantity INTEGER NOT NULL CHECK(quantity>0),
 fulfilled_quantity INTEGER NOT NULL DEFAULT 0 CHECK(fulfilled_quantity>=0), status TEXT NOT NULL DEFAULT 'waiting' CHECK(status IN ('waiting','partial','fulfilled')),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(order_id, book_id), FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE CASCADE, FOREIGN KEY(book_id) REFERENCES books(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_backorders_queue ON backorders(book_id, status, created_at, id);

CREATE TABLE IF NOT EXISTS outbox (
 id INTEGER PRIMARY KEY AUTOINCREMENT, event_type TEXT NOT NULL, payload TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
 status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','sent','failed')), last_error TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, sent_at TEXT
);

CREATE TABLE IF NOT EXISTS subscriptions (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, category_id INTEGER NOT NULL, active INTEGER NOT NULL DEFAULT 1 CHECK(active IN(0,1)),
 next_due_date TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(user_id, category_id), FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE, FOREIGN KEY(category_id) REFERENCES categories(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS subscription_runs (
 id INTEGER PRIMARY KEY AUTOINCREMENT, subscription_id INTEGER NOT NULL, due_date TEXT NOT NULL, order_id INTEGER, status TEXT NOT NULL,
 reason TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(subscription_id, due_date),
 FOREIGN KEY(subscription_id) REFERENCES subscriptions(id) ON DELETE CASCADE, FOREIGN KEY(order_id) REFERENCES orders(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS totp_credentials (
 user_id INTEGER PRIMARY KEY, secret_hash TEXT NOT NULL, secret_encrypted TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN(0,1)),
 last_counter INTEGER, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS api_keys (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, key_hash TEXT NOT NULL UNIQUE,
 scope TEXT NOT NULL CHECK(scope IN ('read_books','read_orders')), label TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL DEFAULT 1 CHECK(active IN(0,1)),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, last_used_at TEXT, FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS api_key_rate_limits (id INTEGER PRIMARY KEY AUTOINCREMENT, api_key_id INTEGER NOT NULL, requested_at INTEGER NOT NULL, FOREIGN KEY(api_key_id) REFERENCES api_keys(id) ON DELETE CASCADE);
CREATE INDEX IF NOT EXISTS idx_api_key_rate ON api_key_rate_limits(api_key_id, requested_at);

CREATE TABLE IF NOT EXISTS permissions (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE, description TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS role_permissions (
 role TEXT NOT NULL, permission_id INTEGER NOT NULL, PRIMARY KEY(role, permission_id), FOREIGN KEY(permission_id) REFERENCES permissions(id) ON DELETE CASCADE
);
INSERT OR IGNORE INTO permissions(name,description) VALUES
 ('books.edit','Edit books'),('coupons.edit','Manage coupons'),('orders.manage','Manage orders'),('reports.view','View reports'),('audit.verify','Verify audit log'),('subscriptions.run','Run subscriptions');
INSERT OR IGNORE INTO role_permissions(role,permission_id) SELECT 'admin',id FROM permissions;
INSERT OR IGNORE INTO role_permissions(role,permission_id) SELECT 'staff',id FROM permissions WHERE name IN ('books.edit','orders.manage','reports.view');
