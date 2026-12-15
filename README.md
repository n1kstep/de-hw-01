# ДЗ 3. Что публикуют в cs.IR

Возьмём 384 статьи из [ДЗ 1](README.hw1.md), которые впервые подали в октябре 2025 года (UTC). Соберём дашборд для тех, кто следит за `cs.IR`. Посмотрим, сколько статей подавали в день и какие ещё метки встречались чаще всего.

1. Загрузим весь [CSV](dbt/analytics/seeds/arxiv_seed.csv) в PostgreSQL через `dbt seed`.
2. Обновим статьи в `ods.arxiv_papers` по `arxiv_id` и пересчитаем витрину за дни из выбранного пакета.
3. Посмотрим графики в Superset.

Airflow и dbt возьмём из [ДЗ 2](README.hw2.md), скрипт для настройки Superset — из [пятого семинара](https://github.com/boyar-vd/HSE_DE_2026/tree/main/lesson_5).

## Что считаем

В [витрине](dbt/analytics/models/arxiv_daily.sql) `dm.arxiv_daily` одна строка на день первой подачи. Ключ — `published_date` типа `date`. Все счётчики целочисленные.

| Столбец | Что считаем за день |
|---|---|
| `papers_count` | Все статьи с меткой `cs.IR`, даже если основная категория другая |
| `ir_only` | Статьи только с `cs.IR` |
| `cs_ai`, `cs_cl`, `cs_lg`, `cs_cv` | Статьи с каждой из четырёх меток |
| `authors_count` | Число авторов по всем статьям. Автора двух статей посчитаем дважды |

Например, у статьи `2510.00694` три метки — `cs.CL`, `cs.AI` и `cs.IR`. Прибавим по единице к `papers_count`, `cs_cl` и `cs_ai`.

Среднее число авторов за период считаем как `sum(authors_count) / sum(papers_count)`, долю статей только с `cs.IR` — как `sum(ir_only) / sum(papers_count)`.

## Как запустить

Проверено на macOS с Python 3, Podman и Compose. Для новой машины выполним `podman machine init --memory 5120`, для запуска — `podman machine start`. Команды выполним из корня репозитория в ветке `hw3`.

```sh
python3 scripts/init_env.py hw3
hw3() { podman compose --env-file .env.hw3 -f compose.hw3.yml "$@"; }
podman build -t localhost/arxiv-hw2-airflow-dbt:2.11.0 .
podman build -t localhost/arxiv-hw3-superset:6.0.0 ./superset
hw3 up -d --no-build
hw3 ps
```

Если при сборке Superset недоступен PyPI, на Mac с Apple Silicon скачаем драйвер и повторим сборку.

```sh
python3 -m pip download --only-binary=:all: --platform manylinux2014_aarch64 --python-version 310 --implementation cp --abi cp310 --no-deps psycopg2-binary==2.9.10 -d superset
```

Логины и пароли найдём в `.env.hw3`. В [Airflow](http://localhost:18081) включим DAG `arxiv_analytics`. Через **Trigger DAG** запустим по очереди `batch_001`, `batch_002` и ещё раз `batch_002`.

## Что получилось

Во второй пакет специально отложили одну статью за 24 октября и пять за 25-е. При пересчёте этих дней dbt учёл и статьи из первого пакета.

| Запуск | Статей в ODS | Дней в DM | 24 октября | 25 октября | Пересчитанные дни |
|---|---:|---:|---:|---:|---|
| `batch_001` | 300 | 25 | 13 | 1 | 1–25 октября |
| `batch_002` | 384 | 31 | 14 | 6 | 24–31 октября |
| Повтор `batch_002` | 384 | 31 | 14 | 6 | 24–31 октября |

После [повторного запуска](evidence/hw3/runs.json) все показатели совпали. По `xmin` видно, что PostgreSQL перезаписал только строки за 24–31 октября.

dbt проверяет, что даты заполнены и не повторяются, а число статей за день совпадает с числом разных ID в ODS. Проверим итоги в PostgreSQL.

```sh
hw3 exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < sql/check_hw3.sql
```

Откроем [дашборд в Superset](http://localhost:13000/superset/dashboard/arxiv-ir/).

![Публикации за октябрь](evidence/hw3/october.png)

В фильтре «Период» выберем **Advanced** и укажем даты с `2025-10-24` до `2025-11-01` (не включая 1 ноября). Нажмём **Apply → Apply filters**. Все шесть карточек обновились, значения совпали с [результатами SQL](evidence/hw3/sql-results.txt).

| Период | Статей | Авторов на статью | Только IR | AI | CL | LG | CV |
|---|---:|---:|---:|---:|---:|---:|---:|
| Весь октябрь | 384 | 6,04 | 31,0% | 144 | 119 | 77 | 31 |
| 24–31 октября | 98 | 6,61 | 28,6% | 41 | 32 | 23 | 10 |

![Дашборд с фильтром за 24–31 октября](evidence/hw3/october-24-31.png)
