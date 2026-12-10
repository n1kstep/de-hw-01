import hashlib
import json
import os
import re
import sys
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import psycopg2
from psycopg2.extras import execute_values


@contextmanager
def db_cursor():
    conn = psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=10,
    )
    try:
        with conn, conn.cursor() as cur:
            yield cur
    finally:
        conn.close()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_batch(folder):
    raw = (folder / "manifest.json").read_bytes()
    manifest = json.loads(raw)
    if manifest["batch_id"] != folder.name:
        raise ValueError("Batch ID mismatch")
    observed_at = datetime.fromisoformat(manifest["observed_at"])
    if observed_at.utcoffset() is None:
        raise ValueError("Missing timezone")

    documents = []
    checksums = {}
    for path in folder.glob("*.xml"):
        data = path.read_bytes()
        checksums[path.name] = digest(data)
        documents.append((folder.name, path.name, data.decode("utf-8")))
    if not documents or checksums != manifest["files"]:
        raise ValueError("XML manifest mismatch")
    return observed_at, digest(raw), documents


def check_pending(cur, batch_id):
    cur.execute("select to_regclass('ods.arxiv_papers')")
    if not cur.fetchone()[0]:
        return

    cur.execute("""
        select b.batch_id
        from ods.arxiv_papers p
        join stg.batches b on b.batch_id = p.source_batch_id
        where b.built_at is null and b.batch_id <> %s
        limit 1
    """, (batch_id,))
    pending = cur.fetchone()
    if pending:
        raise ValueError(f"Pending batch: {pending[0]}")


def already_loaded(cur, batch_id, checksum, observed_at):
    cur.execute("select manifest_sha256, built_at from stg.batches where batch_id = %s", (batch_id,))
    saved_hash, built_at = cur.fetchone() or (None, None)
    if saved_hash and saved_hash != checksum:
        raise ValueError(f"Manifest changed: {batch_id}")
    if built_at:
        return True

    cur.execute("select max(observed_at) from stg.batches where built_at is not null")
    latest = cur.fetchone()[0]
    if latest and observed_at <= latest:
        raise ValueError("Out-of-order batch")
    return saved_hash is not None


def load(batch_id):
    if not re.fullmatch(r"[a-z0-9_]{1,64}", batch_id):
        raise ValueError("Invalid batch ID")
    observed_at, checksum, documents = read_batch(Path("/app/data") / batch_id)

    with db_cursor() as cur:
        check_pending(cur, batch_id)
        if already_loaded(cur, batch_id, checksum, observed_at):
            print(f"{batch_id}: already loaded")
            return

        cur.execute("""
            insert into stg.batches (batch_id, observed_at, manifest_sha256)
            values (%s, %s, %s)
        """, (batch_id, observed_at, checksum))
        execute_values(cur, """
            insert into stg.documents (batch_id, document_name, payload) values %s
        """, documents)
    print(f"{batch_id}: files={len(documents)}")


if __name__ == "__main__":
    load(sys.argv[1])
