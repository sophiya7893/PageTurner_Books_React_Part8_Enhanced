# PageTurner Books — Part 6 Extended (Steps 121–160)

This update is scoped to the supplied Part 6 notes and the explicitly requested desktop catalogue layout.

## Implemented or verified in the supplied project

- Welcome greeting on the home page; escaped Jinja interpolation.
- Server-generated footer year and shared store name in `base.html`.
- Singular/plural/zero catalogue count; 6 books per page; invalid page numbers normalize to page 1; previous/next links remain bounded.
- Integer-paise `money` Jinja filter; cart calculations and free-shipping threshold remain integer paise.
- Friendly 404 and 500 templates; order ownership now returns 404 for a missing/non-owned order.
- Stock classes, low-stock label, 100-character catalogue description, and full detail description.
- Free-shipping hint uses the existing single 50,000-paise constant.
- Login/logout flash messages, empty-cart state, and server-side empty checkout redirect.
- Book-card hover animation, sticky shared header, flash close button, active navigation, back-to-top anchor, password visibility toggle, image fallback, and order-submit loading state.
- Server-side registration validation for required fields, 8-character password, simple email format, lowercase email, and friendly duplicate-email message.
- Search remains parameterized; sort remains restricted to a fixed SQL-expression whitelist.
- Existing admin-only add-book route remains protected by the server-side `@admin_required` decorator.
- Added `/about` page and navigation link. Physical address and customer-support opening hours were not present in the supplied notes, so the page explicitly says these details need owner configuration rather than inventing them.
- Date display filter formats order dates as `31 Oct 2026` style.

## Catalogue layout override requested by project owner

The supplied notes mention four desktop columns, but the explicit project request requires **five columns per row and ten books per page**. The desktop grid is therefore five columns (two rows per full page), tablet is two columns, and phone is one column.

## Preserved scope

No changes were made to 2FA, email OTP, OTP database tables, login challenge flows, or authentication security configuration. The existing database files were retained as supplied; no migrations were run and no schema changes were introduced.

## Known source limitation

The supplied project includes existing features beyond steps 121–160. Guest cart browsing was preserved rather than forcing login to view `/cart`, because the current application deliberately supports guest-session carts. `/orders` and checkout remain protected by the existing login decorator.
