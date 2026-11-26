# PageTurner Books — Part 5 Steps 61–77

This build keeps the existing project and adds Part 5 without replacing the earlier features. Run `python migrate.py` before starting the app. Migration `013_steps_61_77.sql` adds the new tables/columns and is safe to run through the numbered migration runner.

## Implemented

- **61 Idempotent checkout:** one-time random checkout token; only its SHA-256 hash is stored; the database UNIQUE constraint is authoritative; a repeated POST redirects to the original order.
- **62 Edit Placed order:** `/orders/<id>/edit` changes/removes lines in one `BEGIN IMMEDIATE` transaction, restores/claims stock, reruns pricing, coupon minimum, tax and totals.
- **63 Pricing engine:** one `apply_pricing_rules()` function supports Buy X Get Y and category percentage rules in database priority order. Applied rule text and adjustment paise are copied to order lines.
- **64 Gift cards:** random code shown once, hash stored, ledger balance is `SUM(amount_paise)`, redemption happens under the checkout write transaction.
- **65 Backorders:** queue table plus oldest-first allocator. Admin restock allocates stock inside one transaction.
- **66 Optimistic locking:** `books.version`; safe edit updates only `WHERE id=? AND version=?`, then increments the version.
- **67 Keyset API:** `/api/v2/books?after=<id>&limit=10`, `id > ?`, limit capped at 50, `next_cursor` returned.
- **68 Audit hash chain:** `previous_hash + row content` SHA-256 chain and `/admin/audit/verify` reporting the first broken row.
- **69 Outbox:** event rows can be written in the same transaction; sender tracks attempts, never resends `sent`, and marks a third failure `failed`.
- **70 Monthly subscriptions:** due-run table has `UNIQUE(subscription_id,due_date)` so pressing Run twice cannot duplicate the month. Missing address/stock is recorded as skipped.
- **71 TOTP:** RFC-6238 style 6-digit HMAC-SHA1 using only the Python standard library, ±1 time-step window and replay prevention with `last_counter`.
- **72 API keys:** key shown once, SHA-256 hash stored, scopes `read_books`/`read_orders`, immediate deletion, per-key 30/minute rate rows.
- **73 Permissions:** `permissions` + `role_permissions` and dynamic `permission_required()` checks.
- **74 Growth report:** SQL `LAG` and `SUM OVER`; first month percentage is blank.
- **75 Recommendations:** collaborative one-query recommendation endpoint with bestseller fallback and owned-book exclusion.
- **76 Tests:** existing suite plus `tests/test_steps_61_77_unittest.py` with 25 Part-5 invariant tests.
- **77 Stress:** `python stress.py` launches 20 threads against one remaining copy and asserts exactly one success and stock 0.

## Useful URLs

After logging in, customer pages include `/gift-cards`, `/account/api-keys`, `/account/2fa`, and `/recommendations`. Admin/staff pages include `/admin/pricing-rules`, `/admin/audit/verify`, `/admin/growth-report`, and `/admin/outbox` (access depends on the database permissions table).

## Run

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python migrate.py
python -m unittest tests.test_steps_61_77_unittest -v
python stress.py
python app.py
```

All money columns added by Part 5 are INTEGER paise. SQL user values remain parameterized. Concurrency-sensitive checkout, redemption, backorder allocation, order editing and subscription generation use database transactions/constraints rather than Python-only checks.
