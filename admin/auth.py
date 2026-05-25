import hashlib
import json
from pathlib import Path
from dataclasses import dataclass
from typing import Optional

ADMIN_CONFIG_PATH = Path("data/admin_config.json")

DEFAULT_ADMIN = {
    "username": "admin",
    "password_hash": hashlib.sha256("admin888".encode()).hexdigest(),
    "role": "superadmin",
}


@dataclass
class AdminUser:
    username: str
    role: str


def _load_config() -> dict:
    if ADMIN_CONFIG_PATH.exists():
        return json.loads(ADMIN_CONFIG_PATH.read_text(encoding="utf-8"))
    default = {"users": [DEFAULT_ADMIN]}
    ADMIN_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    ADMIN_CONFIG_PATH.write_text(json.dumps(default, indent=2), encoding="utf-8")
    return default


def verify_login(username: str, password: str) -> Optional[AdminUser]:
    config = _load_config()
    pw_hash = hashlib.sha256(password.encode()).hexdigest()
    for user in config.get("users", []):
        if user["username"] == username and user["password_hash"] == pw_hash:
            return AdminUser(username=username, role=user["role"])
    return None


def change_password(username: str, new_password: str) -> bool:
    config = _load_config()
    for user in config["users"]:
        if user["username"] == username:
            user["password_hash"] = hashlib.sha256(new_password.encode()).hexdigest()
            ADMIN_CONFIG_PATH.write_text(json.dumps(config, indent=2), encoding="utf-8")
            return True
    return False


def add_user(username: str, password: str, role: str = "admin") -> bool:
    config = _load_config()
    for user in config["users"]:
        if user["username"] == username:
            return False
    config["users"].append({
        "username": username,
        "password_hash": hashlib.sha256(password.encode()).hexdigest(),
        "role": role,
    })
    ADMIN_CONFIG_PATH.write_text(json.dumps(config, indent=2), encoding="utf-8")
    return True
