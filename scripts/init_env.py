import os
import secrets
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
homework = sys.argv[1] if len(sys.argv) > 1 else "hw2"
env = root / f".env.{homework}"
if env.exists():
    print(f"{env.name} already exists")
else:
    lines = []
    for line in (root / f"{env.name}.example").read_text().splitlines():
        key, value = line.split("=", 1)
        lines.append(f"{key}={value or secrets.token_hex(24)}")
    fd = os.open(env, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w") as stream:
        stream.write("\n".join(lines) + "\n")
    print(f"Created {env.name}")
