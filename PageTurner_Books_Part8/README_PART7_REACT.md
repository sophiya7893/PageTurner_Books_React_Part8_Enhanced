# PageTurner Books – Part 7 React Bookstore

## What was added

This enhancement adds a separate React storefront at `/react-store`. The existing Flask/Jinja storefront, admin area, customer account features, database, login flow and Email OTP two-factor authentication code have been left in place.

### Initial project analysis
- `app.py` creates the Flask application and registers the existing blueprints.
- `api.py` already contained `GET /api/books`; it has been extended to include book description and average rating while keeping paise as the source amount.
- `db.py`, `schema.sql`, and `pageturner.db` are reused. No database schema migration is required for Part 7.
- `auth.py`, `security.py`, the login templates, and the 2FA templates were not edited.
- A pre-change database copy is included as `pageturner_before_part7.db`.

## Implemented assignment steps

1. **Flask API:** `GET /api/books` returns the real SQLite book catalogue as JSON. `GET /api/csrf-token` provides a session CSRF token.
2. **React + Vite:** React function components, Vite config, and a dedicated React entry point are in `react_store/`.
3. **Book cards:** `BookCard` receives a book as props; books are rendered with `.map()` and `key={book.id}`. The real catalogue is loaded from Flask.
4. **Core interactions:** live search, Like count per card, wishlist heart, Flask cart add, and cart count.
5. **Star rating:** `StarRating` displays a rating out of five.
6. **Combined filters:** In stock only and Under Rs 500 work with search.
7–8. **Wishlist:** heart state and wishlist IDs persist in localStorage.
9. **Wishlist page:** `/react-store/wishlist` shows saved books and supports removal.
10. **Dark mode:** state-driven CSS class, persisted after refresh.
11. **Remove confirmation:** cart removal asks “Remove this book?” before deletion.
12. **Temporary message:** cart messages hide after two seconds; `useEffect` cleans up its timer.
13. **Tabs:** book detail dialog switches between Description and Reviews.
14. **Reviews:** Flask JSON endpoints list and add reviews. Empty reviews are rejected; login is required; the existing purchase-before-review rule is retained.
15. **Recently viewed:** last three opened book IDs are shown and persisted.
16. **Loading skeletons:** grey card placeholders appear while the catalogue loads.
17. **Custom hook:** `useLocalStorage(key, startValue)` is used for wishlist, dark mode and recently viewed.
18. **Cart reducer:** `useReducer` handles add, remove, increase, decrease and initial load actions.
19. **Context:** cart and dark mode (along with shared wishlist state) are provided through React Context.
20. **React Router:** Books, Wishlist, Cart and Login pages use client-side navigation. Login redirects to the existing Flask login, which continues to use the existing OTP 2FA process.

## Install and run on Windows

### One-time setup

1. Extract the ZIP into a normal folder, for example `C:\PageTurner_Books_Part7`.
2. Open PowerShell in that folder.
3. Create and activate a Python environment if you do not already have one:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

4. Install Python packages:

```powershell
pip install -r requirements.txt
```

5. Build the React files:

```powershell
cd react_store
npm install
npm run build
cd ..
```

6. Restore your own original `.env` file into the project root if you use Gmail SMTP for OTP delivery. The ZIP intentionally contains `.env.example` only, not live credentials. Keep your original `SECRET_KEY`, `MAIL_USERNAME`, and `MAIL_APP_PASSWORD`; do not generate new values unnecessarily.

### Start the application

From the project root:

```powershell
.\.venv\Scripts\Activate.ps1
python app.py
```

Open:
- Existing bookstore: `http://127.0.0.1:5000/`
- React bookstore: `http://127.0.0.1:5000/react-store`
- Books JSON check: `http://127.0.0.1:5000/api/books`

### React development mode (optional)

Keep Flask running in one terminal. In another terminal:

```powershell
cd react_store
npm run dev
```

Open `http://127.0.0.1:5173/react-store/`. Vite proxies `/api` requests to Flask.

## Demo explanation

1. Start Flask and open `/api/books` first. Explain that Flask reads SQLite and returns JSON.
2. Open `/react-store`. Explain that React calls the API inside `useEffect`, because fetching is a side effect and should not run on every render.
3. Explain `BookCard`: the parent passes one book object through props; `map` creates one card for each record; `key` gives React a stable identity when the list changes.
4. Type `py` in search. React filters the loaded list immediately. Clear the search to show all books. Combine either checkbox with search.
5. Click Like and the heart. Like count is component state; wishlist IDs are stored with the custom localStorage hook.
6. Add a book to cart. The browser sends a CSRF-protected POST to Flask; Flask validates stock and updates the session/database cart. The React context/reducer updates the visible count.
7. Open a book card to show Description and Reviews. Adding a review requires login and a prior purchase, matching the existing store rule.
8. Demonstrate wishlist, cart quantity, remove confirmation, dark mode and recently viewed pages.
9. Open `/login` from the React Login page to show that the existing Flask login and email OTP 2FA remain in control.

## Important notes

- Money is stored and transmitted as integer paise. The React `money()` function formats it as `Rs 1,250.00`.
- No database migration is required. A backup was made before changes as `pageturner_before_part7.db`.
- The React page is separate from the existing Flask templates, so the original storefront styling and 2FA pages are not replaced.
- Do not delete `pageturner.db`, `pageturner_before_part7.db`, or your original `.env` file.
