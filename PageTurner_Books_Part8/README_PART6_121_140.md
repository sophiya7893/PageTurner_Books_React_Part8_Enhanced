# PageTurner Books — Part 6 (Steps 121–140)

This enhanced copy keeps the existing Flask + SQLite project and adds the Part N / Part O trainee tasks plus a visual refresh for the storefront, authentication pages, and admin area.

## Implemented

- 121: Home hero shows `Hello, <name>` for a signed-in user and `Welcome, guest` otherwise. Jinja escaping remains enabled.
- 122: One global footer in `templates/base.html` uses the server-provided current year and store name.
- 123: Catalogue count says `Showing 1 book`, `Showing N books`, or `No books yet`.
- 124: `money()` is the shared Jinja money filter and formats integer paise as `Rs 1,250.00`. `5` paise becomes `Rs 0.05`. Admin numeric form values use `paise_decimal` so templates do not divide paise manually.
- 125: Custom `templates/404.html` with a Back to Home link.
- 126: In-stock/out-of-stock colours are CSS classes in `static/style.css`.
- 127: Book cards show at most 100 description characters plus `...` only when needed; detail page keeps the full description.
- 128: Cart free-shipping hint uses one integer constant: `FREE_SHIPPING_HINT_THRESHOLD_PAISE = 50000`.
- 129: Login flashes `Welcome back`; logout flashes `You have logged out`.
- 130: Empty cart has a Browse Books link and no checkout button. `/checkout` already performs a server-side empty-cart check and redirects.
- 131: Book-card hover lift/shadow uses a 0.2-second CSS transition.
- 132: Book grid is 4 columns desktop, 2 tablet, 1 phone.
- 133: Global header is sticky.
- 134: Shared primary, secondary, and danger button classes are styled centrally.
- 135: Flash success/error styles plus close `x` JavaScript.
- 136: Active navigation state is decided in the base template from `request.path` / endpoint.
- 137: Fixed `Top ↑` anchor links to `#top`; smooth scrolling is CSS.
- 138: Place Order changes to `Please wait...` and is disabled after submit. Existing one-time checkout token remains the server-side duplicate-order protection.
- 139: Show-password checkbox added to user login, register, and admin login.
- 140: Missing/failed book covers become a stable grey title placeholder.

## Visual enhancement

The main header/footer were rebuilt into a consistent storefront shell. User Login, Register and Admin Login are clearly visible when signed out and auth cards are centered. Admin pages gain a sticky dark Store Console bar, active sections, stronger dashboard header, cleaner stats/cards/tables, and responsive behavior.

## Run on Windows PowerShell

```powershell
cd "C:\path\to\PageTurner_Books_Part6_Enhanced"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python migrate.py
python app.py
```

Open `http://127.0.0.1:5000/`.

## Part N answers

Money is stored as integer paise so arithmetic and comparisons are exact and do not inherit floating-point rounding errors; formatting belongs at the display boundary. The footer is in the base template so there is one source of truth shared by every page. `/checkout` must validate the cart on the server because a hidden browser button is only presentation: users can type URLs or craft requests directly.

## Part O answers

Central CSS keeps design consistent and avoids duplicated inline styling. Media queries adapt the same markup to smaller screens without a separate mobile site. Keeping the header/menu in the base template gives every page the same navigation and makes future changes one edit instead of many.
