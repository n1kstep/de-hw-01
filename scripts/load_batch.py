"""Принимаем неизменяемый Atom-пакет по manifest.json (по образцу lesson_4)."""
import argparse
import hashlib
import json
import os
import re
from datetime import datetime
from pathlib import Path

import psycopg2
from psycopg2.extras import execute_values


def connect():
    return psycopg2.connect(
        host=os.environ["POSTGRES_HOST"], dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"], password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=10,
    )


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_batch(folder):
    raw = (folder / "manifest.json").read_bytes()
    manifest = json.loads(raw)
    if manifest["batch_id"] != folder.name:
        raise ValueError("batch_id не совпал с именем каталога")
    observed_at = datetime.fromisoformat(manifest["observed_at"])
    if observed_at.utcoffset() is None:
        raise ValueError("observed_at должен содержать часовой пояс")
    files = manifest["files"]
    if not files or set(files) != {p.name for p in folder.glob("*.xml")}:
        raise ValueError("Список XML-файлов отличается от манифеста")
    documents = []
    for name, checksum in files.items():
        data = (folder / name).read_bytes()
        if digest(data) != checksum:
            raise ValueError(f"{name}: контрольная сумма не совпала")
        documents.append((folder.name, name, data.decode("utf-8")))
    return observed_at, digest(raw), documents


def load(conn, folder):
    observed_at, checksum, documents = read_batch(folder)
    with conn, conn.cursor() as cur:
        cur.execute("select manifest_sha256, built_at from stg.batches where batch_id=%s", (folder.name,))
        existing = cur.fetchone()
        if existing and existing[0] != checksum:
            raise ValueError(f"Манифест пакета {folder.name} изменился")

        cur.execute("select to_regclass('ods.arxiv_papers')")
        if cur.fetchone()[0]:
            cur.execute("""
                select b.batch_id from ods.arxiv_papers p
                join stg.batches b on b.batch_id = p.source_batch_id
                where b.built_at is null and b.batch_id <> %s limit 1
            """, (folder.name,))
            pending = cur.fetchone()
            if pending:
                raise ValueError(f"Сначала завершим пакет {pending[0]}: его изменения уже в ODS")

        if not existing or existing[1] is None:
            cur.execute("select max(observed_at) from stg.batches where built_at is not null")
            latest = cur.fetchone()[0]
            if latest and observed_at <= latest:
                raise ValueError("Новый пакет должен иметь более позднее observed_at")
        if existing:
            print(f"{folder.name}: вход уже принят; повторяем dbt build")
            return
        cur.execute("insert into stg.batches(batch_id,observed_at,manifest_sha256) values (%s,%s,%s)",
                    (folder.name, observed_at, checksum))
        execute_values(cur, "insert into stg.documents(batch_id,document_name,payload) values %s", documents)
    print(f"{folder.name}: записано документов {len(documents)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("batch_id")
    batch_id = parser.parse_args().batch_id
    if not re.fullmatch(r"[a-z0-9_]{1,64}", batch_id):
        parser.error("Недопустимый batch_id")
    connection = connect()
    try:
        load(connection, Path("/app/data") / batch_id)
    finally:
        connection.close()
