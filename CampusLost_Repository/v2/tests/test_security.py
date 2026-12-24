import secrets
import sqlite3
import tempfile
import unittest
from pathlib import Path
from app import create_app


class CampusLostTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "test.db"
        self.admin_password = secrets.token_urlsafe(18)
        self.user_password = secrets.token_urlsafe(18)
        self.app = create_app({
            "TESTING": True,
            "DATABASE": str(self.db),
            "SECRET_KEY": secrets.token_hex(32),
            "ADMIN_PASSWORD": self.admin_password,
            "USER_PASSWORD": self.user_password,
        })
        self.client = self.app.test_client()
        self.form = dict(title="Dompet", kind="Hilang", category="Aksesori", location="Perpustakaan", description="Warna hitam")

    def csrf(self):
        with self.client.session_transaction() as s:
            return s["csrf"]

    def login(self, user="user", password=None):
        self.client.get("/login")
        return self.client.post("/login", data={
            "username": user,
            "password": password if password is not None else (self.admin_password if user == "admin" else self.user_password),
            "csrf_token": self.csrf(),
        })

    def post(self, url, data=None):
        return self.client.post(url, data=dict(data or {}, csrf_token=self.csrf()))

    def test_01_login_success(self):
        self.assertEqual(self.login().status_code, 302)
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_02_wrong_password(self):
        self.assertEqual(self.login(password=secrets.token_urlsafe(18)).status_code, 401)
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_03_user_cannot_access_admin(self):
        self.login()
        self.assertEqual(self.client.get("/admin").status_code, 403)

    def test_04_user_cannot_edit_or_delete(self):
        self.login()
        self.assertEqual(self.post("/reports/new", self.form).status_code, 302)
        self.assertEqual(self.client.get("/reports/1/edit").status_code, 403)
        self.assertEqual(self.post("/reports/1/delete").status_code, 403)
        self.assertIn(b"Dompet", self.client.get("/").data)

    def test_05_admin_can_manage_reports(self):
        self.login("admin")
        self.assertEqual(self.post("/reports/new", self.form).status_code, 302)
        self.assertEqual(self.client.get("/admin").status_code, 200)
        self.assertEqual(self.client.get("/reports/1/edit").status_code, 200)
        self.assertEqual(self.post("/reports/1/edit", dict(self.form, title="Dompet biru", status="Terverifikasi")).status_code, 302)
        self.assertIn(b"Dompet biru", self.client.get("/admin").data)
        self.assertEqual(self.post("/reports/1/delete").status_code, 302)
        self.assertNotIn(b"Dompet biru", self.client.get("/admin").data)

    def test_06_csrf_rejected(self):
        self.login()
        self.assertEqual(self.client.post("/reports/new", data=self.form).status_code, 400)

    def test_07_unauthenticated_redirect(self):
        self.assertEqual(self.client.get("/admin").status_code, 302)
        self.assertEqual(self.client.get("/reports/new").status_code, 302)

    def test_08_password_hashed(self):
        with sqlite3.connect(self.db) as connection:
            hashes = dict(connection.execute("SELECT username,password_hash FROM users"))
        self.assertNotEqual(hashes["admin"], self.admin_password)
        self.assertNotEqual(hashes["user"], self.user_password)
        self.assertTrue(hashes["user"].startswith("scrypt:"))

    def test_09_input_validation(self):
        self.login()
        self.assertEqual(self.post("/reports/new", dict(self.form, title="")).status_code, 400)

    def test_10_logout(self):
        self.login()
        self.assertEqual(self.post("/logout").status_code, 302)
        self.assertEqual(self.client.get("/").status_code, 302)


if __name__ == "__main__":
    unittest.main()
