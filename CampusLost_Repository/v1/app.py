from flask import Flask, render_template, request, redirect, url_for, abort
import sqlite3
from pathlib import Path

app = Flask(__name__)
DATABASE = Path(__file__).resolve().parent / "campuslost.db"

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS barang (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nama TEXT NOT NULL, jenis TEXT NOT NULL,
            lokasi TEXT NOT NULL, deskripsi TEXT NOT NULL
        )""")

def read_form():
    nama, jenis, lokasi, deskripsi = (
        request.form.get(key, "").strip()
        for key in ("nama", "jenis", "lokasi", "deskripsi")
    )
    if not nama or not lokasi or not deskripsi or jenis not in ("Hilang", "Temuan"):
        abort(400, description="Lengkapi semua kolom laporan.")
    return nama, jenis, lokasi, deskripsi

@app.get("/")
def index():
    with get_db() as conn:
        barang = conn.execute("SELECT * FROM barang ORDER BY id DESC").fetchall()
    return render_template("index.html", barang=barang)

@app.post("/tambah")
def tambah():
    with get_db() as conn:
        conn.execute("INSERT INTO barang (nama, jenis, lokasi, deskripsi) VALUES (?, ?, ?, ?)", read_form())
    return redirect(url_for("index"))

@app.route("/edit/<int:id>", methods=["GET", "POST"])
def edit(id):
    with get_db() as conn:
        barang = conn.execute("SELECT * FROM barang WHERE id=?", (id,)).fetchone()
        if barang is None:
            abort(404, description="Laporan barang tidak ditemukan.")
        if request.method == "POST":
            conn.execute("UPDATE barang SET nama=?, jenis=?, lokasi=?, deskripsi=? WHERE id=?", (*read_form(), id))
            return redirect(url_for("index"))
    return render_template("edit.html", barang=barang)

@app.post("/hapus/<int:id>")
def hapus(id):
    with get_db() as conn:
        conn.execute("DELETE FROM barang WHERE id=?", (id,))
    return redirect(url_for("index"))

if __name__ == "__main__":
    init_db()
    print("Database:", DATABASE)
    app.run(host="127.0.0.1", port=5000, debug=False)
