# ДЗ 3. Что публикуют в cs.IR

Посмотрим, сколько статей по информационному поиску появлялось каждый день, как часто встречались другие метки и сколько авторов в среднем работало над статьёй. Дашборд пригодится исследователю, который следит за публикациями arXiv.

Взяли 384 статьи из ДЗ 1 за октябрь 2025 года по дате первой подачи в UTC. У всех есть метка `cs.IR`, в том числе дополнительная. В CSV оставили ID без версии, дату, список категорий и число авторов. [ДЗ 1](README.hw1.md) · [ДЗ 2](README.hw2.md) · [Задание](https://github.com/boyar-vd/HSE_DE_2026/blob/main/hw/hw_3.md)

![Публикации за октябрь](evidence/hw3/october.png)

## Как устроена витрина

Из ДЗ 2 взяли Airflow, PostgreSQL, dbt и отметку об успешной обработке. Для реальных статей выделили отдельную базу и проект dbt. Superset и создание дашборда через Python адаптировали из [пятого семинара](https://github.com/boyar-vd/HSE_DE_2026/tree/main/lesson_5).

1. `dbt_seed` загружает весь [CSV](dbt/analytics/seeds/arxiv_seed.csv) в `stg.arxiv_seed`.
2. `dbt_build` переносит выбранный пакет в `ods.arxiv_papers` по ключу `arxiv_id`, обновляет `dm.arxiv_daily` и запускает тесты.
3. `mark_complete` записывает время первого успеха пакета в `stg.batches`. Superset читает готовую витрину через пользователя `bi_reader`.

В таблице `dm.arxiv_daily` одна строка на день первой подачи. Ключ — `published_date` типа `date`. Остальные столбцы целочисленные. Храним результат в таблице, чтобы при следующей загрузке заменять только затронутые дни. [DAG](dags/arxiv_analytics.py) · [ODS](dbt/analytics/models/arxiv_papers.sql) · [Витрина](dbt/analytics/models/arxiv_daily.sql)

| Столбец | Что считаем за день |
|---|---|
| `papers_count` | Все статьи, каждая один раз |
| `ir_only` | Статьи с единственной меткой `cs.IR` |
| `cs_ai`, `cs_cl`, `cs_lg`, `cs_cv` | Статьи с каждой из четырёх меток. Одна статья может попасть сразу в несколько столбцов |
| `authors_count` | Сумму размеров авторских коллективов. Автор двух статей учитывается дважды |

За выбранный период делим сумму `authors_count` на сумму `papers_count`. Так же считаем долю статей только с IR, взяв в числителе сумму `ir_only`. Для обоих графиков по меткам Superset разворачивает четыре столбца в строки через `values`. [Настройки графиков](scripts/setup_bi.py)

## Как запустить

Проверено на macOS с Python 3, Podman и Compose. У машины Podman 5 ГиБ памяти. Для новой машины подойдёт `podman machine init --memory 5120`, для запуска — `podman machine start`. Команды выполним из корня ветки `hw3`.

```sh
python3 scripts/init_env.py hw3
hw3() { podman compose --env-file .env.hw3 -f compose.hw3.yml "$@"; }
podman build -t localhost/arxiv-hw2-airflow-dbt:2.11.0 .
podman build -t localhost/arxiv-hw3-superset:6.0.0 ./superset
hw3 up -d --no-build
hw3 ps
```

Если при сборке Superset из Podman недоступен PyPI, на Mac с Apple Silicon заранее скачаем драйвер на хосте и повторим сборку. Dockerfile подхватит локальный файл.

```sh
python3 -m pip download --only-binary=:all: --platform manylinux2014_aarch64 --python-version 310 --implementation cp --abi cp310 --no-deps psycopg2-binary==2.9.10 -d superset
```

Логины и пароли лежат в локальном `.env.hw3`. Для Airflow это `AIRFLOW_ADMIN_USER` и `AIRFLOW_ADMIN_PASSWORD`, для Superset — `SUPERSET_ADMIN_USERNAME` и `SUPERSET_ADMIN_PASSWORD`. При первом запуске `superset-init` создаст подключение к PostgreSQL, шесть карточек и фильтр дат. [Шаблон](.env.hw3.example) · [Compose](compose.hw3.yml)

В [Airflow](http://localhost:18081) включим DAG `arxiv_analytics`. Через **Trigger DAG** выберем `batch_id` по порядку из таблицы ниже. Дождёмся успеха каждого запуска. В [Superset](http://localhost:13000/superset/dashboard/arxiv-ir/) откроем дашборд после загрузки. Если он уже открыт, обновим страницу.

## Что получилось

Для проверки инкремента отсортировали статьи по времени подачи и ID. В первый пакет взяли первые 299 статей и 301-ю. Вторая загрузка добавляет оставшуюся статью за 24 октября, ещё пять за 25-е и шесть новых дней. Дата первой подачи для одного ID фиксирована.

| Запуск | Статей в ODS | Дней в DM | 24 октября | 25 октября | Пересчитанные дни |
|---|---:|---:|---:|---:|---|
| `batch_001` | 300 | 25 | 13 | 1 | 1–25 октября |
| `batch_002` | 384 | 31 | 14 | 6 | 24–31 октября |
| Повтор `batch_002` | 384 | 31 | 14 | 6 | 24–31 октября |

Для каждой даты пакета заново считаем все статьи из ODS за этот день. При повторе значения всех показателей за 31 день совпали. Последний запрос группирует строки по `xmin` — номеру транзакции, которая их записала. У 1–23 октября номер остаётся прежним, у 24–31 октября меняется с каждым повтором второго пакета. [Прогоны](evidence/hw3/runs.json) · [Логи](evidence/hw3/tasks.txt)

dbt проверяет уникальность и заполненность даты и сверяет число статей за каждый день с количеством разных ID в ODS. После каждого запуска посмотрим строки витрины и итоги за два периода. [Тест ключа](dbt/analytics/models/schema.yml) · [Сверка с ODS](dbt/analytics/tests/check_papers_count.sql) · [SQL](sql/check_hw3.sql)

```sh
hw3 exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < sql/check_hw3.sql
```

В фильтре «Период» выберем **Advanced**, начало `2025-10-24`, конец `2025-11-01` (исключительно), затем **Apply → Apply filters**. Меняются все шесть карточек. Значения в BI и [выводе PostgreSQL](evidence/hw3/sql-results.txt) совпали.

| Период | Статей | Авторов на статью | Только IR | AI | CL | LG | CV |
|---|---:|---:|---:|---:|---:|---:|---:|
| Весь октябрь | 384 | 6,04 | 31,0% | 144 | 119 | 77 | 31 |
| 24–31 октября | 98 | 6,61 | 28,6% | 41 | 32 | 23 | 10 |

![Дашборд с фильтром за 24–31 октября](evidence/hw3/october-24-31.png)
