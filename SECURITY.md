# Security Audit: Library Book Management System

Audit date: 22 December 2026
Auditor: Ayoub Ouarain (own application, scanned locally)
Tools: Semgrep 1.190.0 (SAST, --config auto, 304 rules), Bandit (SAST), manual code review, manual DAST checks with curl, OWASP ZAP 2.17.1 active scan against the local app (23 December 2026, report in reports/zap-report.html).

## Summary

Semgrep: 4 findings. Bandit: 2 findings (1 high, 1 low). Manual review: 5 further issues tools did not flag. No SQL injection and no XSS found: all queries are parameterized and Jinja autoescaping is on.

## Findings

| # | Finding | Severity | Source | Location | Fix |
|---|---------|----------|--------|----------|-----|
| 1 | Flask debug mode enabled, Werkzeug debugger exposed | High | Semgrep, Bandit B201 | app.py:200 | debug=False, control via environment |
| 2 | Hardcoded secret key in source, session cookies forgeable | High | Bandit B105, manual | app.py:9 | Load from environment variable |
| 3 | Plaintext password storage and comparison | High | Manual | app.py login, init_db | Werkzeug generate_password_hash / check_password_hash |
| 4 | Default credentials admin/admin123 seeded and in README | High | Manual | app.py init_db | Create admin from environment, force change |
| 5 | No CSRF protection on add/edit/delete/login forms | Medium | Semgrep (3 forms) | templates/*.html | CSRF tokens on all POST forms |
| 6 | Session cookie flags not set (Secure, SameSite) | Medium | Manual DAST | app config | SESSION_COOKIE_HTTPONLY/SAMESITE/SECURE |
| 7 | Missing security headers (CSP, X-Frame-Options, X-Content-Type-Options) | Low | Manual DAST | response headers | after_request header hook |
| 8 | Server banner discloses Werkzeug/Python versions | Low | Manual DAST | Server header | Production WSGI server, suppress banner |

## What was already done right

- Parameterized SQL everywhere (? placeholders): no SQL injection surface.
- Jinja autoescaping, no |safe filters: stored XSS via book fields blocked.
- Delete is POST-only and login-required; all book routes behind login_required.
- Input validation on year/quantity with error handling.

## Reports

- reports/semgrep-before.json
- reports/bandit-before.json
- reports/manual-dast-before.txt

## Status: 7 fixed, 1 documented (22 December 2026)

Seven of the 8 findings fixed in code; finding 8 (server banner) is documented for deployment:
1. Debug off by default (FLASK_DEBUG=1 to enable locally).
2. Secret key from SECRET_KEY environment variable, random per-process fallback.
3. Passwords hashed with Werkzeug generate_password_hash, verified with check_password_hash.
4. No default credentials: admin account created only when ADMIN_PASSWORD is set.
5. CSRF tokens on all POST forms, validated with secrets.compare_digest. Semgrep's Django CSRF rule initially kept flagging the Flask templates; triaged as false positive and suppressed with nosemgrep comments explaining why.
6. Session cookie HttpOnly + SameSite=Lax, Secure behind COOKIE_SECURE=1.
7. CSP, X-Frame-Options DENY, X-Content-Type-Options nosniff, Referrer-Policy no-referrer on every response.
8. Banner: run behind a production WSGI server in deployment (documented, not code).

Verification: functional test passed (login works, POST without CSRF token returns 400, security headers present).
Re-scan: Semgrep 4 findings -> 0. Bandit 2 findings -> 0.
Reports: reports/semgrep-after.json, reports/bandit-after.json, original code in reports/app-before.py.txt.

## OWASP ZAP active scan (23 December 2026)

ZAP 2.17.1, spider and active scan against http://127.0.0.1:5000 after manual authenticated exploration, 3,982 requests. Raw report: reports/zap-report.html. Summary: 2 High, 1 Medium, 1 Low, 3 Informational alert types.

Triage:
- High, SQL Injection (3 instances, POST /books/1/edit, title and author): false positive. Every query in app.py uses parameterized placeholders, verified by code review and by Semgrep finding no SQL injection. The boolean comparison is confused by the edit flow itself: a successful edit changes the stored title/author and redirects to the book list, so response content changes with the submitted value without any injection.
- High, Spring4Shell CVE-2022-22965 (2 instances): false positive. This is a Flask/Python application with no Spring Framework or Java. ZAP's evidence is the 400 response from CSRF validation rejecting the probe.
- Medium, CSP missing frame-ancestors, form-action, base-uri: valid. Fixed by extending the Content-Security-Policy header with frame-ancestors 'none', form-action 'self', base-uri 'self'.
- Low, Server header leaks Werkzeug/Python versions: known, already finding 8. The Flask development server sets this banner; deployment behind a production WSGI server removes it.
- Informational, authentication request and session management identified, user agent fuzzer: expected behaviour, no action.

Caveat recorded honestly: ZAP's report insights show a 100% authentication failure rate for its automated re-authentication, because the login form's CSRF token was not refreshed in the form-based auth configuration. The spider and active scan still reached authenticated pages (book list and edit endpoints returned 200 with content) using the session from manual exploration, but automated re-login did not succeed. A re-run with corrected anti-CSRF token handling in ZAP is the remaining verification step.
