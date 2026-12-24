# CampusLost — Secure Containerized Application (v2)

Versi praktikum terpisah dari v1. Tidak memodifikasi database atau container v1. Data v2 mulai kosong.
## Menjalankan di Windows (PowerShell VS Code)
1. Ekstrak ZIP ke folder CampusLost_Secure. Buka folder yang berisi app.py dan Dockerfile.
2. Jalankan `py setup_secrets.py` untuk membuat file .env dan password acak. Catat password secara privat.
3. Jalankan `docker build -t campuslost:v2 .`
4. Jalankan satu baris:
   ```powershell
   docker run -d --name campuslost-v2 -p 127.0.0.1:5002:5000 --env-file .env -v campuslost-v2-data:/app/data --cap-drop ALL --security-opt no-new-privileges:true campuslost:v2
   ```
5. Buka http://127.0.0.1:5002. Username admin atau user; password dari .env.
6. Jika berhenti, `docker start campuslost-v2`. Bila masalah, cek `docker logs campuslost-v2`.
7. Password dibuat ketika database pertama kali diinisialisasi; mengganti .env tidak otomatis mengganti hash akun lama. Jangan hapus volume jika ingin menyimpan laporan.

## Kontrol keamanan
- Authentication: username/password dengan hash scrypt dari Werkzeug; cookie session HTTP-only dan SameSite=Lax.
- Authorization: role admin (create/read/update/delete) dan user (create/read). Pemeriksaan pada server, bukan hanya tampilan.
- Least privilege: user tidak dapat mengelola laporan, proses Linux non-root UID 10001, hak kapabilitas container dijatuhkan melalui opsi run.
- Secret management: .env lokal; .gitignore dan .dockerignore mengecualikan secret, database, dan file cache. SQLite tidak memerlukan password server database.
- CSRF: token pada seluruh form POST, server memvalidasi sebelum autentikasi/endpoint dijalankan.
- SQL injection: kueri dengan parameter; validasi field laporan; Jinja escape otomatis.
- Container: python:3.12-slim, non-root, Gunicorn, Docker volume untuk database.
- Logging: login, kegagalan login, penolakan akses, create/update/delete tanpa mencatat password.
- Pembatasan: demonstrasi lokal, bukan produksi. HTTPS, pembatasan percobaan login, pengelolaan akun skala banyak, rotasi secret, backup dan vulnerability scan belum diimplementasikan. Jangan membuka akses ke internet; jangan memasukkan data sensitif. Untuk HTTPS aktifkan COOKIE_SECURE=1 di deployment yang benar.

## Pengujian wajib dan screenshot
- Login admin dan user benar: halaman dashboard.
- Password salah: pesan penolakan.
- Login user lalu buka http://127.0.0.1:5002/admin : HTTP 403.
- Login admin lalu buka /admin: dapat memverifikasi/mengubah/menghapus.
- Secret: screenshot Dockerfile dan .dockerignore, app.py bagian os.environ. Jangan screenshot isi .env atau output setup_secrets.py.
- Container: `docker exec campuslost-v2 id` (UID 10001 diharapkan, bukan root).
- `docker ps`, `docker images`, `docker logs campuslost-v2` untuk dokumentasi.
- Cek penolakan akses dari akun user bahkan jika URL langsung dipanggil.
- Jalankan automated tests di luar container: `py -m pip install -r requirements.txt`, lalu `py -m unittest discover -s tests -v`. Tes membuat database dan secret sementara, tidak menyentuh database v2.

## Pengingat
Jangan unggah .env, database, password atau output terminal yang menampilkan secret ke GitHub/laporan.
