# PageTurner Books – React storefront setup (Windows)

## What this package contains

This ZIP contains the complete supplied PageTurner Flask/SQLite project and its Part 7 React/Vite storefront. The React storefront includes the book catalogue, live search, stock/price filters, book details, ratings/reviews, wishlist, cart controls, dark mode, recently viewed titles, and React Router pages. The React navigation also links to the existing Flask profile, orders, addresses, checkout, contact, FAQ and admin workflows.

**Important scope note:** the supplied project is not a complete React rewrite of every account, checkout, admin and security screen. Those workflows remain implemented by the existing Flask/Jinja backend and templates so that login, email OTP, order processing, permissions and database logic are not broken. The React storefront is the modern React customer catalogue interface; the rest of the existing Flask functionality is preserved and linked from its Explore menu.

## Requirements

- Python 3.11 or newer
- Node.js LTS (includes npm)
- Internet connection for the first-time Python and npm dependency installation
- Windows 10/11 and PowerShell or Command Prompt

## Easiest way to run

1. Extract the ZIP completely, for example to `C:\PageTurner_Books_React`.
2. Open the extracted folder.
3. Double-click `RUN_PAGETURNER_REACT.bat`.
4. Wait for the Python packages and React packages to install and for Vite to build the React files. The first run can take a few minutes.
5. When Flask starts, open **http://127.0.0.1:5000/react-store** in Chrome or Edge.
6. Keep the black command window open while using the website. Press `Ctrl+C` in it to stop Flask.

## Manual PowerShell steps

Open PowerShell in the extracted project root (the folder containing `app.py`):

```powershell
python --version
node --version
npm --version
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
cd react_store
npm install
npm run build
cd ..
python app.py
```

Open `http://127.0.0.1:5000/react-store`.

If PowerShell blocks activation, skip activation and use the interpreter directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

## Optional React development mode

For development with hot reload, keep Flask running in one terminal. Open a second terminal:

```powershell
cd C:\PageTurner_Books_React\react_store
npm run dev
```

Open the URL printed by Vite (normally `http://127.0.0.1:5173/react-store/`). Stop each server with `Ctrl+C` in its own terminal.

## Useful checks

- React page: `http://127.0.0.1:5000/react-store`
- Flask book API: `http://127.0.0.1:5000/api/books`
- Original Flask homepage: `http://127.0.0.1:5000/`
- Run tests after installing dependencies: `python -m pytest -q`

## Database and email safety

- Keep the included `pageturner.db` and any database backup files. Do not delete them to fix a frontend issue.
- Before running migrations against your own database, make a backup with `python backup.py`, then review `SETUP_WINDOWS.md` and run `python migrate.py` only if needed.
- The ZIP does not include your private `.env` credentials. If you use email OTP, restore your own `.env` file in the project root and use your own Gmail App Password. Never share or upload that file.
- Do not use the Flask development server for public production hosting.

## Troubleshooting

**`python` is not recognized:** install Python from python.org and enable “Add Python to PATH”. Reopen the terminal. If your Windows installation uses the Python launcher, try `py --version` and replace `python` with `py` in the setup commands.

**`npm` is not recognized:** install the current Node.js LTS release, then close and reopen PowerShell.

**`npm install` fails:** check internet connectivity, then run `cd react_store` followed by `npm install` again.

**Port 5000 is busy:** stop the other Flask process or close the terminal that is already running PageTurner.

**React page shows a missing JS/CSS file:** from the project root run `cd react_store`, `npm install`, `npm run build`, then return to the root and restart `python app.py`.

**Email OTP does not arrive:** confirm that your own `.env` file has the correct mail settings and Gmail App Password. Do not put credentials in React source files.
