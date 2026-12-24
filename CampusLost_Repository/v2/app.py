import os
import logging
import secrets
import sqlite3
from functools import wraps
from pathlib import Path

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

CATEGORIES = ("Elektronik", "Dokumen", "Aksesori", "Pakaian", "Lainnya")
TYPES = ("Hilang", "Temuan")
STATUSES = ("Terbuka", "Terverifikasi", "Selesai")


def create_app(config=None):
    app = Flask(__name__)
    app.logger.setLevel(logging.INFO)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY"),
        DATABASE=os.environ.get("DATABASE", str(Path(__file__).parent / "data" / "campuslost.db")),
        SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1",
        MAX_CONTENT_LENGTH=32 * 1024,
    )
    if config:
        app.config.update(config)
    if not app.config["SECRET_KEY"] or len(app.config["SECRET_KEY"]) < 32:
        raise RuntimeError("SECRET_KEY harus diatur melalui environment variable (min. 32 karakter).")

    def db():
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DATABASE"])
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys=ON")
        return g.db

    @app.teardown_appcontext
    def close_db(error=None):
        if "db" in g:
            g.db.close()

    def initialize():
        Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
        db().executescript("""
            CREATE TABLE IF NOT EXISTS users (
              id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
              password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','user'))
            );
            CREATE TABLE IF NOT EXISTS reports (
              id INTEGER PRIMARY KEY, title TEXT NOT NULL, kind TEXT NOT NULL,
              category TEXT NOT NULL, location TEXT NOT NULL, description TEXT NOT NULL,
              status TEXT NOT NULL DEFAULT 'Terbuka',
              owner_id INTEGER NOT NULL REFERENCES users(id), created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
        """)
        for role in ("admin", "user"):
            if db().execute("SELECT 1 FROM users WHERE username=?", (role,)).fetchone() is None:
                password = app.config.get(role.upper() + "_PASSWORD") or os.environ.get(role.upper() + "_PASSWORD")
                if not password or len(password) < 12:
                    raise RuntimeError(f"Atur {role.upper()}_PASSWORD dengan minimal 12 karakter sebelum startup pertama.")
                db().execute("INSERT INTO users(username,password_hash,role) VALUES (?,?,?)",
                             (role, generate_password_hash(password), role))
        db().commit()

    with app.app_context():
        initialize()

    @app.before_request
    def load_user():
        g.user = db().execute("SELECT id,username,role FROM users WHERE id=?",
                              (session.get("uid"),)).fetchone()
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(32)
        if request.method == "POST":
            supplied = request.form.get("csrf_token", "")
            if not secrets.compare_digest(session["csrf"], supplied):
                abort(400, description="Token keamanan tidak valid. Muat ulang halaman.")

    @app.context_processor
    def context():
        return dict(csrf_token=session.get("csrf"), categories=CATEGORIES, kinds=TYPES, statuses=STATUSES)

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self'; img-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        response.headers["Cache-Control"] = "no-store"
        return response

    def login_required(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if not g.user:
                return redirect(url_for("login"))
            return fn(*args, **kwargs)
        return wrapped

    def admin_required(fn):
        @wraps(fn)
        @login_required
        def wrapped(*args, **kwargs):
            if g.user["role"] != "admin":
                app.logger.warning("access_denied user_id=%s path=%s", g.user["id"], request.path)
                abort(403)
            return fn(*args, **kwargs)
        return wrapped

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.user:
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            username = request.form.get("username", "").strip().lower()[:100]
            password = request.form.get("password", "")[:1024]
            account = db().execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
            if account and check_password_hash(account["password_hash"], password):
                session.clear()
                session["uid"] = account["id"]
                session["csrf"] = secrets.token_urlsafe(32)
                app.logger.info("login_success user_id=%s", account["id"])
                return redirect(url_for("dashboard"))
            app.logger.warning("login_failed")
            flash("Username atau password salah.", "error")
            return render_template("login.html"), 401
        return render_template("login.html")

    @app.post("/logout")
    @login_required
    def logout():
        session.clear()
        return redirect(url_for("login"))

    @app.get("/")
    @login_required
    def dashboard():
        query = request.args.get("q", "").strip()[:100]
        kind = request.args.get("kind", "")
        rows = db().execute(
            "SELECT reports.*, users.username FROM reports JOIN users ON users.id=reports.owner_id "
            "WHERE (title LIKE ? OR location LIKE ?) AND (?='' OR kind=?) ORDER BY reports.id DESC",
            (f"%{query}%", f"%{query}%", kind if kind in TYPES else "", kind),
        ).fetchall()
        counts = db().execute("SELECT COUNT(*) total, SUM(kind='Hilang') lost, SUM(kind='Temuan') found, SUM(status='Selesai') done FROM reports").fetchone()
        return render_template("dashboard.html", reports=rows, counts=counts, query=query, kind=kind)

    def get_report(id):
        report = db().execute("SELECT * FROM reports WHERE id=?", (id,)).fetchone()
        if report is None:
            abort(404)
        return report

    def parse_form():
        values = tuple(request.form.get(k, "").strip() for k in ("title", "kind", "category", "location", "description"))
        title, kind, category, location, description = values
        if not (1 <= len(title) <= 100 and kind in TYPES and category in CATEGORIES
                and 1 <= len(location) <= 120 and 1 <= len(description) <= 1000):
            abort(400, description="Data tidak valid. Periksa kembali isian laporan.")
        return values

    @app.route("/reports/new", methods=["GET", "POST"])
    @login_required
    def create_report():
        if request.method == "POST":
            db().execute("INSERT INTO reports(title,kind,category,location,description,owner_id) VALUES (?,?,?,?,?,?)",
                         (*parse_form(), g.user["id"]))
            db().commit()
            app.logger.info("report_created user_id=%s", g.user["id"])
            flash("Laporan berhasil ditambahkan.", "success")
            return redirect(url_for("dashboard"))
        return render_template("report_form.html", report=None)

    @app.route("/reports/<int:id>/edit", methods=["GET", "POST"])
    @admin_required
    def edit_report(id):
        report = get_report(id)
        if request.method == "POST":
            status = request.form.get("status")
            if status not in STATUSES:
                abort(400)
            db().execute("UPDATE reports SET title=?,kind=?,category=?,location=?,description=?,status=? WHERE id=?",
                         (*parse_form(), status, id))
            db().commit()
            app.logger.info("report_updated admin_id=%s report_id=%s", g.user["id"], id)
            flash("Laporan berhasil diperbarui.", "success")
            return redirect(url_for("admin"))
        return render_template("report_form.html", report=report)

    @app.post("/reports/<int:id>/delete")
    @admin_required
    def delete_report(id):
        get_report(id)
        db().execute("DELETE FROM reports WHERE id=?", (id,))
        db().commit()
        app.logger.info("report_deleted admin_id=%s report_id=%s", g.user["id"], id)
        flash("Laporan berhasil dihapus.", "success")
        return redirect(url_for("admin"))

    @app.get("/admin")
    @admin_required
    def admin():
        reports = db().execute("SELECT reports.*,users.username FROM reports JOIN users ON users.id=reports.owner_id ORDER BY reports.id DESC").fetchall()
        return render_template("admin.html", reports=reports)

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def error(error):
        return render_template("error.html", error=error), error.code

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000, debug=False)
