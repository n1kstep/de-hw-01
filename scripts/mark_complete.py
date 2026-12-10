import sys

from load_batch import db_cursor


def complete(batch_id):
    with db_cursor() as cur:
        cur.execute("""
            update stg.batches
            set built_at = coalesce(built_at, clock_timestamp())
            where batch_id = %s
            returning built_at
        """, (batch_id,))
        row = cur.fetchone()
        if row is None:
            raise ValueError(f"Unknown batch: {batch_id}")
        print(f"{batch_id}: built_at={row[0].isoformat()}")


if __name__ == "__main__":
    complete(sys.argv[1])
