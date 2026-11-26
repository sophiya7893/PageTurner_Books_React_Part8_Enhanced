# Testing guide — Part 6 Extended

Run from the project directory after installing `requirements.txt` in a virtual environment.

```bash
python -m compileall -q .
python -m unittest discover -s tests -v
python -m flask --app app run
```

Manual acceptance checks:

1. Open `/`: greeting changes between guest and signed-in states; count uses correct singular/plural/empty wording.
2. With at least 10 books, verify page 1 has 6 cards and desktop renders five cards in each of two rows. Resize to tablet (two columns) and phone (one column).
3. Try `/?page=0`, `/?page=-1`, and `/?page=abc`; each should show page 1. Verify Next is absent on the last page.
4. Verify money examples: 125000 paise → `Rs 1,250.00`; 5 paise → `Rs 0.05`.
5. Open a nonexistent URL and verify the custom 404 page. In a controlled test environment only, trigger an application error and verify the custom 500 page.
6. Verify card descriptions truncate at 100 characters while book detail shows the full description.
7. Verify cart line subtotals, grand total, and free-shipping hint; manually open `/checkout` with an empty cart and verify it redirects to `/cart`.
8. Register with missing fields, a password shorter than 8 characters, `a@b`, a valid email, and a duplicate email. Verify server-side messages.
9. Search for a title fragment and for the text `' OR 1=1 --`; verify it is treated as ordinary search text.
10. Sign in as one customer and open another customer's order ID; it should return 404.
11. Sign in as a normal user and manually open `/admin/book/add`; it should return 403.
12. Verify flash close controls, password visibility toggles, image placeholders, and the `Please wait...` order button state.

The test commands should be run against a disposable development database if existing test suites create or modify records. No test in this guide requires enabling or modifying 2FA/email OTP.
