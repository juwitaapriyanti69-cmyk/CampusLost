# CampusLost — Secure Containerized Application

Sistem informasi barang hilang dan temuan di lingkungan kampus berbasis Flask, SQLite, dan Docker. Project individu mata kuliah Cloud Computing: Build → Containerize → Test → Secure → Document.

## Struktur
- `v1/`: aplikasi awal (CRUD). Hanya untuk demonstrasi lokal sebelum hardening.
- `v2/`: aplikasi dengan authentication, RBAC, least privilege, secret management, CSRF, dan security logging.
- `screenshots/`: tempat bukti dokumentasi pengujian praktikum.

## Menjalankan v1
Buka PowerShell dari folder repository:
```powershell
cd v1
docker build -t campuslost:v1 .
docker run -d --name campuslost-v1 -p 127.0.0.1:5001:5000 campuslost:v1
```
Akses http://127.0.0.1:5001. Database dibuat otomatis dalam container; data v1 tidak dipertahankan jika container dihapus. Jangan membuka v1 ke jaringan publik.

## Menjalankan v2
Buka PowerShell dari folder repository:
```powershell
cd v2
py setup_secrets.py
docker build -t campuslost:v2 .
docker run -d --name campuslost-v2 -p 127.0.0.1:5002:5000 --env-file .env -v campuslost-v2-data:/app/data --cap-drop ALL --security-opt no-new-privileges:true campuslost:v2
```
Akses http://127.0.0.1:5002. Login sebagai `admin` atau `user` dengan password yang dibuat secara lokal. Jika nama container sudah ada pada laptop, jalankan `docker start campuslost-v1 campuslost-v2` untuk container yang telah dikonfigurasi, bukan membuat ulang.

## Role dan fitur
| Fitur | ADMIN | USER |
|---|---|---|
| Login, logout, baca dan cari laporan | Ya | Ya |
| Membuat laporan hilang/temuan | Ya | Ya |
| Mengedit, memverifikasi, menghapus | Ya | Tidak |
| Mengakses /admin | Ya | Tidak (403) |

## Security assessment & controls
| Asset | Threat | Vulnerability awal | Risk | Control v2 |
|---|---|---|---|---|
| Akses aplikasi | Akses tanpa izin | Tidak ada login | High | Authentication, session |
| Laporan | Perubahan tanpa izin | Tidak ada RBAC | High | Server-side RBAC |
| Form mutasi | CSRF | Tidak ada token | High | CSRF token |
| Container | Privilege escalation | Berjalan sebagai root | Medium | USER appuser, cap-drop ALL, no-new-privileges |
| Secret | Kebocoran konfigurasi | Belum ada pengelolaan secret | High | Environment variable, .dockerignore, .gitignore |
| Aktivitas aplikasi | Penyalahgunaan sulit ditelusuri | Tidak ada audit log pengguna | Medium | Security event logging |

Prinsip Zero Trust: autentikasi, otorisasi setiap akses yang dilindungi, pembatasan hak sesuai role, validasi permintaan, dan monitoring. Password disimpan sebagai hash scrypt; SQL menggunakan parameter.

## Pengujian
```powershell
docker images
docker ps
docker exec campuslost-v1 id
docker exec campuslost-v2 id
docker exec campuslost-v2 python -c "import os; print('Secret configured:', bool(os.getenv('SECRET_KEY'))); print('File .env exists in container:', os.path.exists('/app/.env'))"
docker logs campuslost-v2 2>&1 | Select-String "login_success|login_failed|access_denied|report_created|report_updated|report_deleted"
```
Uji login benar dan salah, akses /admin sebagai USER (403), fungsi admin, dan bukti non-root. Tes otomatis di folder v2: `py -m pip install -r requirements.txt` lalu `py -m unittest discover -s tests -v`.

## Batasan
Praktikum lokal; bukan production. Belum mencakup HTTPS, rate limiting login, pengelolaan banyak akun, rotasi secret, dan vulnerability scanning. Jangan unggah `.env`, password, database, atau screenshot yang menampilkan secret.
