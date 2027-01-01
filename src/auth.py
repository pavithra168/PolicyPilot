"""Users and passwords. Add a user:  python -m src.auth <username> <role>"""
import hashlib
import hmac
import json
import os
import sys
from getpass import getpass
from pathlib import Path

USERS_FILE = Path("users.json")
ROLES = {"hr_admin", "executive", "legal", "employee"}


def load_users() -> dict:
    return json.loads(USERS_FILE.read_text()) if USERS_FILE.exists() else {}


def hash_password(password: str, salt: bytes) -> str:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1).hex()


def add_user(username: str, password: str, role: str) -> None:
    if role not in ROLES:
        raise ValueError(f"Role must be one of: {', '.join(sorted(ROLES))}")
    users = load_users()
    salt = os.urandom(16)
    users[username] = {"salt": salt.hex(), "hash": hash_password(password, salt), "role": role}
    USERS_FILE.write_text(json.dumps(users, indent=2))


def check_login(username: str, password: str) -> bool:
    user = load_users().get(username)
    salt = bytes.fromhex(user["salt"]) if user else b"0" * 16
    digest = hash_password(password, salt)  # hash even for unknown users
    return bool(user) and hmac.compare_digest(digest, user["hash"])


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python -m src.auth <username> <role>")
    password = getpass("Password: ")
    if len(password) < 8:
        sys.exit("Use at least 8 characters.")
    add_user(sys.argv[1], password, sys.argv[2])
    print("User saved.")