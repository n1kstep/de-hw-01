"""Однократно создаёт локальный .env.hw2 по образцу рядом с compose.hw2.yml."""
import os
import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]
env = root / ".env.hw2"
if env.exists():
    print(f"{env.name} уже существует")
else:
    lines = []
    for line in (root / ".env.hw2.example").read_text().splitlines():
        key, value = line.split("=", 1)
        lines.append(f"{key}={value or secrets.token_hex(24)}")
    with os.fdopen(os.open(env, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as stream:
        stream.write("\n".join(lines) + "\n")
    print(f"Создан {env.name}")
