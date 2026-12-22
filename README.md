# Library Book Management System

Minimal runnable Flask + SQLite implementation of the course project
(Web-Based Database Management System, library book management case study),
hardened after a security audit. See SECURITY.md for the findings, fixes,
and before/after scan reports.

## Run it

1. Install dependencies (once):

   `python -m pip install -r requirements.txt`

2. Set the environment variables before starting the server. The admin
   account is only created when ADMIN_PASSWORD is set, and sessions use
   SECRET_KEY. In PowerShell:

   ```powershell
   $env:SECRET_KEY = "replace-with-a-long-random-value"
   $env:ADMIN_PASSWORD = "replace-with-a-strong-password"
   ```

3. Start the server:

   `python app.py`

4. Open http://127.0.0.1:5000 in your browser and log in as `admin`
   with the ADMIN_PASSWORD you set.

The SQLite database file `site.db` is created automatically on first run.
It is listed in .gitignore and should not be committed.

Optional environment variables: `FLASK_DEBUG=1` enables debug mode for
local development only, and `COOKIE_SECURE=1` marks the session cookie
Secure when the app runs behind HTTPS.

## Layout

- app.py: routes, session login, CRUD
- templates/: login.html, book_list.html, book_form.html (base.html layout)
- static/style.css: styling
- site.db: SQLite database (created on first run, not committed)
- requirements.txt: pinned dependencies
- SECURITY.md: audit findings, fixes, and verification
- reports/: raw before/after scan reports and the original app code

## Security

This app was audited with Semgrep (SAST) and Bandit, plus manual code
review and manual DAST checks. Semgrep went from 4 findings to 0 and
Bandit from 2 findings to 0 after the fixes. An authenticated OWASP ZAP active scan was also run; triage is in SECURITY.md.
