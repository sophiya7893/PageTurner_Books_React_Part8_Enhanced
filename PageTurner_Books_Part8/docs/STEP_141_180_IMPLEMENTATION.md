# PageTurner Books — Steps 141–180 implementation and verification

This update builds on the existing Flask/SQLite project. Existing login, email OTP/2FA, role permissions, checkout token, reservation, coupon, wishlist, review, audit, API, and admin systems are retained.

## Implemented/retained feature map

- 141 low-stock badge (threshold constant; visible stock badge now includes 5).
- 142 breadcrumb trail includes Home and Books links.
- 143/163 deletion confirmation uses one shared HTML dialog (with native confirm fallback).
- 144 order status class is derived from the status string; CSS owns status colours.
- 145 cart count already supplied globally by the existing Flask context processor.
- 146 live title filtering on the currently displayed catalogue cards.
- 147 cart quantity stepper; server-side quantity and stock validation retained.
- 148 character-counter hook for 200-character textareas where present.
- 149 password-match hint; server validation retained.
- 150 existing persistent theme toggle retained.
- 151 wishlist database uniqueness and per-user filtering retained from the existing implementation.
- 152 purchase-verified one-review-per-user-per-book validation and rating aggregation retained.
- 153 catalogue pagination is now six books per page (LIMIT/OFFSET); invalid page normalization retained.
- 154 server-side search and sort whitelist retained and expanded by the existing catalogue.
- 155 server-side coupon validation/discount calculation retained.
- 156 checkout stock reduction and order creation remain in one transaction with conditional stock update and idempotency token.
- 157 customer cancellation added for the initial Placed/Pending state; ownership and transaction checks apply and stock is restored once.
- 158 login lockout and change-password implementation retained.
- 159 CSRF now uses secrets.token_hex and secrets.compare_digest; invalid/missing tokens return 403.
- 160 admin dashboard, role guard and CSV export retained.
- 161 flash messages auto-dismiss after three seconds; manual close remains.
- 162 existing rating display retained.
- 164 lazy loading and fixed cover aspect ratio added.
- 165 existing responsive hamburger menu retained.
- 166 description/details/reviews tabs added.
- 167 persistent grid/list layout added.
- 168 native registration constraints retained and validation states styled.
- 169 live cart line/grand total preview added; server recalculates on submit.
- 170 invoice print layout retained and print-only styles strengthened.
- 171 shimmer skeletons added and hidden when DOMContentLoaded fires.
- 172 client-side price range filter added (within the current page of results).
- 173 client-side sort buttons added (within the current page of results).
- 174 FAQ page with five single-open accordion questions added.
- 175 one shared Quick View dialog added.
- 176 book-cover hover zoom added.
- 177 checkout progress indicator added to the existing checkout flow.
- 178 password strength meter added; server validation retained.
- 179 recently viewed widget added; localStorage stores only IDs and server endpoint skips deleted books.
- 180 copy order number added to invoice page.

## Important scope notes

The original application uses `Placed` as its initial order state, not `Pending`; customer cancellation therefore permits `Placed` and `Pending` only, and refuses all later statuses. The original catalogue also has server-side filtering and sorting; the new instant filter/sort controls act on the currently loaded six-book page, while the server-side controls remain authoritative for the complete catalogue. Existing project data and database migrations are preserved; do not run migrations against your only database copy.

## Test commands (Windows PowerShell)

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py -m compileall -q .
py -m unittest discover -s tests -v
py -m flask --app app run --debug
```

Before testing against your own database, close the app and copy the `.db` file to a dated backup. Do not put `.env`, live database files, `.venv`, or `__pycache__` into a source-code ZIP. Restore your `.env` locally with your own secret key and mail credentials.
