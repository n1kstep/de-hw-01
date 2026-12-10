import json
import os
import re
import sys
from contextlib import contextmanager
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


def read_batch(folder):
    manifest = json.loads((folder / "manifest.json").read_text())
    documents = [
        (folder.name, path.name, path.read_bytes().decode("utf-8"))
        for path in folder.glob("*.xml")
    ]
    if not documents:
        raise ValueError("Empty batch")
    return manifest["observed_at"], documents


def check_order(cur, observed_at):
    cur.execute("""
        select 1 from stg.batches
        where built_at is not null and observed_at >= %s
        limit 1
    """, (observed_at,))
    if cur.fetchone():
        raise ValueError("Out-of-order batch")


def load(batch_id):
    if not re.fullmatch(r"[a-z0-9_]{1,64}", batch_id):
        raise ValueError("Invalid batch ID")

    with db_cursor() as cur:
        cur.execute("select observed_at, built_at from stg.batches where batch_id = %s", (batch_id,))
        batch = cur.fetchone()
        if batch:
            observed_at, built_at = batch
            if built_at is None:
                check_order(cur, observed_at)
            print(f"{batch_id}: already loaded")
            return

        observed_at, documents = read_batch(Path("/app/data") / batch_id)
        check_order(cur, observed_at)
        cur.execute("insert into stg.batches (batch_id, observed_at) values (%s, %s)", (batch_id, observed_at))
        execute_values(cur, """
            insert into stg.documents (batch_id, document_name, payload) values %s
        """, documents)
    print(f"{batch_id}: files={len(documents)}")


if __name__ == "__main__":
    load(sys.argv[1])
