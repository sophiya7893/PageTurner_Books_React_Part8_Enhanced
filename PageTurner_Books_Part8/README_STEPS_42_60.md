# PageTurner Books — Enhancements for Steps 42–60

This folder contains the existing PageTurner Books Flask/SQLite project with the Steps 42–60 enhancement files integrated. The project is provided as source files; the Windows virtual environment is intentionally not included because virtual environments are machine-specific.

## Start on Windows (VS Code or File Explorer)

1. Extract the entire ZIP folder to a normal writable folder, such as `C:\Projects\PageTurner_Books_Steps_42_60`.
2. Install Python 3.11 or newer and enable **Add Python to PATH** in the installer.
3. Double-click `START_PAGETURNER.bat`, or open this folder in VS Code and run the same commands from its terminal.
4. The startup file creates `.venv`, installs `requirements.txt`, backs up the included database before migration, applies database migrations, and starts Flask.
5. Open `http://127.0.0.1:5000`.

## Start manually in VS Code

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python migrate.py
python app.py
```

Then visit `http://127.0.0.1:5000`.

## Steps 42–60 features

- 42–45: recently viewed books, author pages, release dates, compare books
- 46–49: bundles, flash sales, gift wrap, loyalty points
- 50–53: helpful review votes, review moderation, book requests, shared wishlists
- 54–56: price history, bulk pricing, sales chart
- 57–60: staff permissions, customer data export, account deletion, dark mode

## Database safety

- Keep `pageturner.db` and the `migrations` folder together with the source code.
- The startup script makes `pageturner-before-steps-42-60.db` before the first migration if a database is present.
- Never delete your only database copy. If you are installing this over a different existing project, make a separate backup before copying files.

## Notes

- `PAGETURNER_DATABASE` can point the application/migration runner to another SQLite database path.
- Install dependencies in the project virtual environment; do not copy the old `.venv` from another computer.
