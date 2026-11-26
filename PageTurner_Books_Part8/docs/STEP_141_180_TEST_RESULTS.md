# Steps 141–180 — Verification Results

## Automated checks completed

- Python syntax compilation: PASS (`python -m compileall -q .`)
- JavaScript syntax check: PASS (`node --check static/app.js`)
- Automated project tests: PASS (60 passed)
- Jinja template compilation: PASS (included in the automated suite)
- FAQ route: PASS
- Public book summary endpoint: PASS, including missing-book 404
- Catalogue page size: PASS (six book cards on page one)
- CSRF missing-token rejection: PASS (HTTP 403)
- Lockout columns migration: PASS
- Customer order cancellation: PASS; stock restored once, repeated cancellation does not restore it again
- Five failed login attempts: PASS; account receives a 15-minute lockout timestamp
- Migration 014 on a disposable copy of the supplied `pageturner.db`: PASS

## Before using your own database

1. Close the running Flask server.
2. Keep a separate backup of `pageturner.db`.
3. Copy `.env.example` to `.env` and add your own secret key and Gmail App Password if you use email OTP/2FA.
4. Run `python migrate.py` to apply migration 014.
5. Run `python -m pytest -q` and then start the app.

Automated checks do not replace a final browser-based acceptance test of email delivery, two-factor login, payment-provider integration, and responsive appearance on your own machine.
