"""Generate local demo credentials once. Never commit .env."""
from pathlib import Path
import secrets

path = Path(__file__).resolve().parent / ".env"
if path.exists():
    print(".env sudah tersedia. Gunakan password yang disimpan di file tersebut secara privat.")
else:
    config = {
        "SECRET_KEY": secrets.token_hex(32),
        "ADMIN_PASSWORD": secrets.token_urlsafe(18),
        "USER_PASSWORD": secrets.token_urlsafe(18),
        "COOKIE_SECURE": "0",
    }
    with path.open("x", encoding="ascii") as file:
        for key, value in config.items():
            file.write(f"{key}={value}\n")
    print("File .env dibuat. Simpan password ini secara privat; jangan screenshot atau unggah ke GitHub.")
    print("Username admin | Password:", config["ADMIN_PASSWORD"])
    print("Username user  | Password:", config["USER_PASSWORD"])
