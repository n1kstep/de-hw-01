import os
import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]
env = root / ".env.hw2"
if env.exists():
    print(f"{env.name} already exists")
else:
    lines = []
    for line in (root / ".env.hw2.example").read_text().splitlines():
        key, value = line.split("=", 1)
        lines.append(f"{key}={value or secrets.token_hex(24)}")
    fd = os.open(env, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w") as stream:
        stream.write("\n".join(lines) + "\n")
    print(f"Created {env.name}")
