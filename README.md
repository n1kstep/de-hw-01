# ДЗ 2. Версии статей arXiv в Airflow

К ДЗ 1 добавим историю версий. Для повторяемости возьмём три вымышленные статьи в формате Atom. У всех есть метка `cs.IR` (в том числе дополнительная), первая подача — октябрь 2025 года по UTC. [ДЗ 1](README.hw1.md) · [Условие](https://github.com/boyar-vd/HSE_DE_2026/blob/main/hw/hw_2.md) · [Данные](sample_data)

1. `load_batch` загрузит все XML из папки пакета в PostgreSQL. Имя папки задаёт `batch_id`, а `manifest.json` — время наблюдения.
2. `dbt_build` разберёт статьи, обновит ODS и историю, выполнит проверки.
3. `mark_complete` запишет время первого успешного запуска пакета.

Compose, snapshot и проверку интервалов взяли из [семинара 4](https://github.com/boyar-vd/HSE_DE_2026/tree/e1e9fd74c51e66224f0577b21872dcb4899bb3ba/lesson_4). [DAG](dags/arxiv_etl.py) · [Граф задач](evidence/arxiv_etl.dot)

## Что храним

| Слой | Одна строка |
|---|---|
| `stg.batches` | Пакет с ключом `batch_id text` и временем наблюдения, загрузки и успеха (`observed_at`, `loaded_at`, `built_at` типа `timestamptz`) |
| `stg.documents` | XML в `payload text`, ключ — `(batch_id, document_name)` |
| `stg.paper_entries` | Один `entry` из XML, включая дубли |
| `ods.arxiv_papers` | Последняя версия по `arxiv_id text` и её пакет `source_batch_id` |
| `dds.arxiv_paper_history` | Версия статьи с интервалом `[dbt_valid_from, dbt_valid_to)`. У текущей версии конец равен `NULL` |

Версия — `integer`, заголовок, аннотация, ссылка и основная категория — `text`, авторы и категории — `text[]`, даты подачи и обновления — `timestamptz`. [Разбор XML](dbt/models/stg/paper_entries.sql)

За запуск берём один пакет по возрастанию `observed_at`. В ODS добавляем новые статьи и обновляем только при росте версии. Опоздавшая v2 остаётся в STG, если уже есть v3. Если статья пропущена, её интервал остаётся открытым. [Модель ODS](dbt/models/ods/arxiv_papers.sql) · [Snapshot SCD2](dbt/snapshots/arxiv_paper_history.sql)

При повторе `batch_id` снова запускаем `dbt build` на XML из STG. Если запуск прервался после записи в ODS, повторим его до загрузки следующего пакета. Для исправленных файлов используем новый `batch_id`.

## Как запустить

Проверено на macOS с Python 3, Podman и Compose. Для новой машины выполним `podman machine init --memory 5120`, для запуска — `podman machine start`.

```sh
git switch hw2
python3 scripts/init_env.py
hw2() { podman compose --env-file .env.hw2 -f compose.hw2.yml "$@"; }
podman build -t localhost/arxiv-hw2-airflow-dbt:2.11.0 .
hw2 up -d --no-build
```

Если база создана до удаления SHA-256, один раз сделаем старое поле необязательным.

```sh
hw2 exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "alter table stg.batches alter column manifest_sha256 drop not null"'
```

В Airflow включим `arxiv_etl`. Через **Trigger DAG** запустим пакеты по очереди из таблицы ниже. Логин и пароль — `AIRFLOW_ADMIN_USER` и `AIRFLOW_ADMIN_PASSWORD` в `.env.hw2`. [Airflow](http://localhost:18080) · [Compose](compose.hw2.yml)

## Что получилось

| `batch_id` | Результат | ODS / разных ID | DDS / открытых версий |
|---|---|---:|---:|
| `batch_001` | A v1 и B v3 | 2 / 2 | 2 / 2 |
| `batch_002` | A v2, B осталась v3, добавилась C v1 | 3 / 3 | 4 / 3 |
| `batch_002` повторно | Все строки четырёх таблиц совпали | 3 / 3 | 4 / 3 |
| `batch_bad` | Дубль A v2, `dbt_build` упал, `built_at` пуст | 3 / 3 | 4 / 3 |

У A изменилась аннотация. Snapshot закрыл v1 и открыл v2 в момент наблюдения второго пакета, 2 ноября в 12:00 UTC. dbt также проверяет метку, даты подачи и пересечения интервалов. [Запуски](evidence/runs.json) · [Логи](evidence/task-logs.txt)

После каждого запуска проверим все слои одним скриптом. [SQL](sql/check.sql) · [Результат](evidence/sql-results.txt)

```sh
hw2 exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < sql/check.sql
```
