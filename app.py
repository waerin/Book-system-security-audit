"""Library Book Management System - Flask + SQLite (course project)."""
import os
import secrets
import sqlite3
from functools import wraps

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1",
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "site.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute(
        """CREATE TABLE IF NOT EXISTS user (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               username VARCHAR(50) UNIQUE NOT NULL,
               password VARCHAR(128) NOT NULL)"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS book (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               title VARCHAR(200) NOT NULL,
               author VARCHAR(100),
               isbn VARCHAR(20) UNIQUE,
               publisher VARCHAR(100),
               publish_year INTEGER,
               category VARCHAR(50),
               quantity INTEGER DEFAULT 1)"""
    )
    admin_pw = os.environ.get("ADMIN_PASSWORD")
    if admin_pw and not conn.execute("SELECT 1 FROM user WHERE username='admin'").fetchone():
        conn.execute(
            "INSERT INTO user (username, password) VALUES ('admin', ?)",
            (generate_password_hash(admin_pw),),
        )
    if not conn.execute("SELECT 1 FROM book LIMIT 1").fetchone():
        conn.executemany(
            "INSERT INTO book (title, author, isbn, publisher, publish_year, category, quantity)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                ("The Pragmatic Programmer", "Andrew Hunt", "9780201616224",
                 "Addison-Wesley", 1999, "Software", 3),
                ("Clean Code", "Robert C. Martin", "9780132350884",
                 "Prentice Hall", 2008, "Software", 5),
            ],
        )
    conn.commit()
    conn.close()


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if "username" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapper


@app.before_request
def csrf_protect():
    if request.method == "POST":
        token = session.get("csrf_token")
        if not token or not secrets.compare_digest(token, request.form.get("csrf_token", "")):
            abort(400)


@app.context_processor
def inject_csrf():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return {"csrf_token": session["csrf_token"]}


@app.after_request
def security_headers(resp):
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self'; "
        "frame-ancestors 'none'; form-action 'self'; base-uri 'self'"
    )
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp


@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        conn = get_db()
        row = conn.execute(
            "SELECT * FROM user WHERE username=?", (username,)
        ).fetchone()
        conn.close()
        if row and check_password_hash(row["password"], password):
            session["username"] = username
            return redirect(url_for("book_list"))
        flash("Invalid username or password.")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/books")
@login_required
def book_list():
    q = request.args.get("q", "").strip()
    conn = get_db()
    if q:
        like = "%{}%".format(q)
        books = conn.execute(
            "SELECT * FROM book WHERE title LIKE ? OR author LIKE ? OR isbn LIKE ?",
            (like, like, like),
        ).fetchall()
    else:
        books = conn.execute("SELECT * FROM book ORDER BY id").fetchall()
    conn.close()
    return render_template("book_list.html", books=books, q=q)


def _read_book_form(form):
    title = form.get("title", "").strip()
    if not title:
        return None, "Title is required."
    try:
        year_raw = form.get("publish_year", "").strip()
        year = int(year_raw) if year_raw else None
    except ValueError:
        return None, "Publish year must be a number."
    try:
        qty_raw = form.get("quantity", "").strip()
        qty = int(qty_raw) if qty_raw else 1
    except ValueError:
        return None, "Quantity must be a number."
    return (
        {
            "title": title,
            "author": form.get("author", "").strip(),
            "isbn": form.get("isbn", "").strip(),
            "publisher": form.get("publisher", "").strip(),
            "publish_year": year,
            "category": form.get("category", "").strip(),
            "quantity": qty,
        },
        None,
    )


@app.route("/books/add", methods=["GET", "POST"])
@login_required
def book_add():
    if request.method == "POST":
        data, err = _read_book_form(request.form)
        if err:
            flash(err)
            return render_template("book_form.html", book=None)
        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO book (title, author, isbn, publisher, publish_year, category, quantity)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)",
                (data["title"], data["author"], data["isbn"], data["publisher"],
                 data["publish_year"], data["category"], data["quantity"]),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            flash("A book with that ISBN already exists.")
            conn.close()
            return render_template("book_form.html", book=None)
        conn.close()
        return redirect(url_for("book_list"))
    return render_template("book_form.html", book=None)


@app.route("/books/<int:book_id>/edit", methods=["GET", "POST"])
@login_required
def book_edit(book_id):
    conn = get_db()
    book = conn.execute("SELECT * FROM book WHERE id=?", (book_id,)).fetchone()
    if book is None:
        conn.close()
        return redirect(url_for("book_list"))
    if request.method == "POST":
        data, err = _read_book_form(request.form)
        if err:
            flash(err)
            conn.close()
            return render_template("book_form.html", book=book)
        conn.execute(
            "UPDATE book SET title=?, author=?, isbn=?, publisher=?, publish_year=?,"
            " category=?, quantity=? WHERE id=?",
            (data["title"], data["author"], data["isbn"], data["publisher"],
             data["publish_year"], data["category"], data["quantity"], book_id),
        )
        conn.commit()
        conn.close()
        return redirect(url_for("book_list"))
    conn.close()
    return render_template("book_form.html", book=book)


@app.route("/books/<int:book_id>/delete", methods=["POST"])
@login_required
def book_delete(book_id):
    conn = get_db()
    conn.execute("DELETE FROM book WHERE id=?", (book_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("book_list"))


if __name__ == "__main__":
    init_db()
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
