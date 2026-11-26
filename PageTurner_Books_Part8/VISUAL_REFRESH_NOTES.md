# PageTurner Books — visual enhancement notes

This update preserves the existing Flask/SQLite project and adds a responsive visual layer.

## Visual updates
- More polished online-bookstore home hero, category pills and book cards.
- Local `static/images/book-placeholder.svg` fallback for missing book-cover image files.
- Consistent centered customer login and registration cards.
- Distinct green admin dashboard header, KPI cards, management quick links and responsive tables.
- Seven-day revenue bar graph on the admin dashboard, using the existing `revenue_by_day` values from the dashboard route.
- Responsive layout for smaller screens.
- Dark theme colors extended to customer and admin components. The existing early theme initialization in `base.html` remains in place to reduce light-theme flashes.

## Run locally on Windows
1. Extract the ZIP.
2. Open the `pageturner-books` folder in VS Code.
3. Create/activate a virtual environment if needed.
4. Install dependencies: `python -m pip install -r requirements.txt`
5. Run migrations: `python migrate.py`
6. Start the application using `python app.py` (or `START_PAGETURNER.bat`).
7. Open the local URL printed by Flask, usually `http://127.0.0.1:5000/`.
8. Hard refresh with `Ctrl+F5` if the browser caches the old stylesheet.

## Important
- Existing book cover images are in `static/images/`. Books whose image filename is not present use the local placeholder rather than a broken-image icon.
- Use a test database for checkout/concurrency tests. `stress.py` is destructive to the test book's stock/order state depending on its configuration.
- Run `python -m pytest -q` after installing the requirements. Test execution was not verified in this editing environment because Flask is not installed here.
- Do not use the development secret key or demo credentials in a production deployment.
