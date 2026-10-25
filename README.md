# AgriBridge — SIP Review II Prototype

A demo farmer-to-market marketplace built with Python Flask, SQLite, HTML, CSS and Jinja templates.

## Features
- Browse and search produce listings
- Filter by crop
- Add a produce listing
- Submit a buyer order request with quantity validation
- Dashboard statistics and recent buyer requests
- JSON API at `/api/listings`
- Health endpoint at `/api/health`
- SQLite database created automatically on first run
- Sample listings are inserted for demonstration

## Run on Windows
1. Install Python 3.10 or later.
2. Extract this ZIP to a folder, for example `C:\AgriBridge`.
3. Open Command Prompt or PowerShell in that folder.
4. Create and activate a virtual environment (optional but recommended):

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

5. Install dependency:

   ```powershell
   pip install -r requirements.txt
   ```

6. Start the application:

   ```powershell
   python app.py
   ```

7. Open `http://127.0.0.1:5000` in your browser.

The `agribridge.db` SQLite database is created in the same folder. Stop the server with Ctrl+C.

## API quick test
- `GET http://127.0.0.1:5000/api/health`
- `GET http://127.0.0.1:5000/api/listings`

## Review II demo flow
1. Open the dashboard and show sample listings.
2. Search for a crop or filter by crop.
3. Add a new produce listing using the form.
4. Submit a buyer request for an available quantity.
5. Show that the dashboard statistics and recent requests update.
6. Open `/api/listings` to demonstrate the frontend-connected backend API.

## Honest project scope
This is a functional prototype, not a production marketplace. It does not yet include real user authentication, payment processing, live market-price feeds, transport booking, or a trained ML model. Current prices and records are sample/demo data. These can be future enhancements.
