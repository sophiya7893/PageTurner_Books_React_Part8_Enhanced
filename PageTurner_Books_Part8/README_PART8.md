# PageTurner Books — Part 8 Enhancement Pack

This is an additive enhancement to the uploaded PageTurner Books project. It preserves the Parts 1–7 storefront, Flask routes, React storefront, existing database records, login/Email OTP, and the existing subscription system.

## Existing subscription — preserved

The existing subscription implementation is already present in this project and has **not** been replaced or redesigned. These existing files/routes are retained:

- `advanced_features.py` — customer subscribe, my subscriptions, cancel subscription, admin subscription management, subscription processing route.
- `templates/subscribe.html` — existing customer subscribe form.
- `templates/user_subscriptions.html` — existing customer subscriptions page.
- `templates/subscriptions.html` — existing admin subscription dashboard.

Existing URLs:
- `/subscribe`
- `/my-subscriptions`
- `/admin/subscriptions`

The React Explore menu now links to the existing `/subscribe` and `/my-subscriptions` pages. Do not delete or rename the existing subscription files.

## Before starting

- Use Python 3.11 (the source project was built around Python 3.11).
- Use Node.js 20 or newer and npm.
- Extract the ZIP into a short folder path, for example `C:\PageTurner_Books_Part8`.
- Do not delete the existing `pageturner.db`.
- Do not skip the database backup.

## Windows PowerShell — running steps

Open PowerShell in the extracted project folder.

### 1. Create and activate the Python environment

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation for this terminal, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### 2. Configure environment variables

Copy `.env.example` to `.env` and fill in your own values if email/OTP is enabled. Never commit `.env` to Git.

```powershell
Copy-Item .env.example .env
```

The ZIP intentionally does not include the uploaded `.env` file or its credentials.

### 3. Back up the database

```powershell
python backup.py
```

Confirm that the backup file was created before continuing.

### 4. Apply the Part 8 migration

```powershell
python migrate.py
```

The migration runner should report:

```text
Applied 015_part8_features.sql
Database migrations are up to date.
```

The migration is numbered and tracked by the existing migration runner. Running the migration command again should report that the database is up to date. It reuses the existing `book_categories` and `price_history` tables and does not alter the existing subscription tables.

### 5. Install and build React

```powershell
cd react_store
npm install
npm run build
cd ..
```

This builds the React source into `static/react-store/assets`, which is what Flask serves at `/react-store`.

For development with Vite hot reload, use a second terminal:

```powershell
cd react_store
npm run dev
```

Open the Vite URL shown in the terminal (normally `http://localhost:5173`). The Vite proxy forwards `/api` requests to Flask at `http://127.0.0.1:5000`.

### 6. Start Flask

In the first terminal, from the project root:

```powershell
python app.py
```

Open:

- React storefront: `http://127.0.0.1:5000/react-store`
- Existing Flask storefront: `http://127.0.0.1:5000/`
- Existing subscription form: `http://127.0.0.1:5000/subscribe`
- Existing customer subscriptions: `http://127.0.0.1:5000/my-subscriptions`

Sign in using your existing account. Use an existing admin account for admin-only pages and API routes.

## Part 8 feature map and explanation

All money fields are integer paise. The React storefront uses its existing `money(paise)` formatter. New CSS is in `react_store/src/styles.css`; no new React styles are written as inline style attributes.

| # | Feature | Where to try it | How it works |
|---:|---|---|---|
| 1 | ISBN-13 | Admin book form or React Admin → Book management | Removes spaces/dashes, validates the alternating 1/3 checksum, stores a normalized ISBN, and rejects duplicates. Catalogue search includes ISBN. |
| 2 | Multiple categories | Admin book form; React Books page | The existing `book_categories` many-to-many table is reused. Flask returns category counts and filters books with selected category IDs (OR matching) alongside search, sort and pagination. |
| 3 | Compare books | Compare checkbox on book cards; `/react-store/compare` | React stores selected book IDs in localStorage, caps selection at three, and displays title, author, price, stock and rating. Lowest price is highlighted. |
| 4 | Share | Open a book card and select Share | Copies the book URL. If clipboard access is unavailable, the URL is shown in a selectable text field. |
| 5 | Keyboard shortcuts | React Books page | `/` focuses the search input unless another editable control has focus. Escape clears the focused search field. The `useEffect` cleanup removes the listener. |
| 6 | Price history | Book details modal | Existing `price_history` is reused. Admin price edits save old/new paise values. The latest history row determines the Price dropped badge; the detail modal lists up to five entries. |
| 7 | My shelves | Book details → Add to shelf; `/react-store/shelves` | Shelves belong to a user ID. Composite primary key prevents the same book appearing twice on a shelf. Rename/delete/remove endpoints check ownership. |
| 8 | Notify me | Open an out-of-stock book | One row per user/book is enforced by a unique constraint. Admin waiting counts are available in the React admin book-management view. |
| 9 | Notification bell | Header bell; `/react-store/notifications` | Restocking from zero creates notifications for waiting users. Header polls every 30 seconds; a 401 response stops the timer after logout. A notification is user-scoped and can be marked read individually or all at once. |
| 10 | Delivery checker | Book details modal | Six-digit pincode is checked in Flask. The first digit selects the configured delivery days; Sundays are skipped. The last pincode is kept in the session. |
| 11 | Gift option | Existing Flask checkout | The gift checkbox reveals recipient name. Gift message has a live counter and Flask rejects messages longer than 150 characters. Gift fields are saved with the order and shown on order history/invoice. Existing paid gift wrapping remains available. |
| 12 | Printable invoice | Existing Orders page → View invoice | Existing invoice route checks order ownership. Invoice number is stored as `INV-YYYY-NNNN`; Print uses `window.print()` and existing print CSS hides navigation/buttons. |
| 13 | Bought together | Book details modal | A self-join of `order_items` counts books appearing in the same orders, excludes the current and out-of-stock books, and returns up to three. |
| 14 | Book requests | `/react-store/requests`; admin `/react-store/admin-requests` | Customers can create up to five open requests; duplicate open titles are rejected per user. Admin approval/rejection is role-protected. |
| 15 | Login lock | Existing `/login` page | The uploaded project already had a five-failure / five-minute Flask lock. The login response now shows a seconds countdown while locked. |
| 16 | Admin activity log | `/react-store/admin-log` | Admin-only API returns the latest 50 rows and supports action filtering. Existing admin mutations are captured, and Part 8 API book/request mutations write explicit details. |

### React admin pages

- `/react-store/admin-books` — add a book with ISBN, price and stock; see waiting counts; update stock.
- `/react-store/admin-requests` — approve or reject Part 8 book requests.
- `/react-store/admin-log` — view/filter the last 50 admin activity rows.

Flask still enforces admin authorization. Hiding a React page is not treated as security.

## Important API routes

- `GET /api/part8/books?q=&category=&sort=&page=`
- `POST /api/part8/admin/books`
- `PATCH /api/part8/admin/books/<book_id>`
- `POST /api/part8/books/<book_id>/categories`
- `GET /api/part8/books/<book_id>/price-history`
- `GET /api/part8/books/<book_id>/bought-together`
- `POST /api/part8/books/<book_id>/notify`
- `GET /api/part8/notifications`
- `POST /api/part8/notifications/read-all`
- `POST /api/part8/books/<book_id>/delivery`
- `GET|POST /api/part8/shelves`
- `POST /api/part8/requests`
- `GET /api/part8/requests`
- `GET /api/part8/admin/requests`
- `POST /api/part8/admin/requests/<request_id>`
- `GET /api/part8/admin/log`

POST/PATCH/DELETE requests must include the existing CSRF token mechanism. React's `postJSON()` helper retrieves and sends the token.

## Recommended test order

Test one task before beginning the next. Back up the database before schema work. Use a separate development database if you want to preserve the uploaded sample data.

1. **ISBN:** Add `978-0-306-40615-7` (accepted); try `978-0-306-40615-8` (rejected); add a second book with the valid ISBN (duplicate rejected).
2. **Categories:** Select two category chips and combine with search; move to page 2.
3. **Compare:** Select three books, attempt a fourth, change catalogue page, return to compare and refresh.
4. **Share:** Block clipboard permission and confirm the fallback URL field appears.
5. **Keyboard:** Press `/` on the catalogue; type `/` in an input; press Escape while search is focused.
6. **Price history:** Change a price from 50000 to 45000 paise using admin edit; confirm history and badge.
7. **Shelves:** Create shelves as two different users; confirm they cannot see each other's shelves; add the same book twice.
8. **Notify:** Click Notify twice; check only one request row exists.
9. **Notifications:** Restock from zero; check notification count, mark read, then log out and inspect the Network tab after the polling interval.
10. **Delivery:** Test pincode `12` using Postman (400); test a valid six-digit pincode and confirm the result is not Sunday.
11. **Gift:** Submit 151 characters directly through Postman (400); submit a valid gift and inspect Orders.
12. **Invoice:** Log in as User A and request User B's order invoice; expected response is 403 with no order data.
13. **Bought together:** Use test orders containing multiple books and confirm out-of-stock books are excluded.
14. **Requests:** Submit six open requests (the sixth must be rejected); test duplicate title; approve/reject as admin.
15. **Login lock:** Enter the wrong password five times; confirm correct password is refused until the countdown ends.
16. **Admin log:** Make add/edit/delete/stock/request changes; confirm entries; request the log as a normal user (403).

## Git workflow — one branch per task

If this extracted ZIP is not already inside your Git repository, initialize Git and save the current project as the baseline first:

```powershell
git init
git add .
git commit -m "Baseline: PageTurner Books before Part 8"
```

Commit after each task and merge only after the task passes its checks. Example for Task 1:

```powershell
git checkout -b part8-task-01-isbn
git add .
git commit -m "Part 8 Task 1: ISBN-13 validation"
git checkout main
git merge part8-task-01-isbn
```

Repeat with `part8-task-02-categories`, `part8-task-03-compare`, and so on.

## Verification notes

- Python syntax compilation passed for the modified Python modules.
- The numbered migration `015_part8_features.sql` was applied successfully to a copy of the uploaded database using the project's actual `migrate.py` runner; a second run reported the database was up to date.
- ISBN sample checksum checks passed: `978-0-306-40615-7` is valid and `978-0-306-40615-8` is invalid.
- The full Flask/pytest suite and React production build were not executed in this environment because Flask was not installed here and npm dependencies could not be downloaded. Run the install/build/test commands above on your Windows machine before treating the full project as production-ready.
