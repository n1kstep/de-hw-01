import os
import subprocess

import psycopg2

conn = psycopg2.connect(
    host="postgres",
    dbname=os.environ["POSTGRES_DB"],
    user=os.environ["POSTGRES_USER"],
    password=os.environ["POSTGRES_PASSWORD"],
)
conn.autocommit = True
with conn.cursor() as cur:
    cur.execute("select 1 from pg_database where datname = 'superset'")
    if not cur.fetchone():
        cur.execute("create database superset")
    cur.execute("select 1 from pg_roles where rolname = 'bi_reader'")
    if not cur.fetchone():
        cur.execute("create role bi_reader login password %s", (os.environ["BI_PASSWORD"],))
    cur.execute("grant usage on schema dm to bi_reader")
    cur.execute("grant select on dm.arxiv_daily to bi_reader")
conn.close()

subprocess.run(["superset", "db", "upgrade"], check=True)
subprocess.run(["superset", "init"], check=True)
subprocess.run(["python", "/app/course_scripts/setup_bi.py"], check=True)
