# ДЗ 2. Как менялись статьи arXiv

В ДЗ 1 мы собирали через API статьи с меткой `cs.IR` за октябрь 2025 года по дате первой подачи (UTC). Здесь добавим Airflow и сохраним историю аннотаций. Для проверки возьмём три небольших **учебных Atom-файла** с вымышленными статьями. Так у двух запусков будет одинаковый вход и мы точно знаем, какая версия должна победить. [Решение ДЗ 1](README.hw1.md) · [Исходный коммит ДЗ 1](https://github.com/n1kstep/de-hw-01/tree/e37a5ac9a460d6f612584bd0f67f24482b6b6fa0) · [Задание](https://github.com/boyar-vd/HSE_DE_2026/blob/main/hw/hw_2.md)

## Как идут данные

```text
manifest.json → stg.batches
                    ↓
papers.xml → stg.documents → stg.paper_entries → ods.arxiv_papers → dds.arxiv_paper_history
```

1. `load_batch` прочитает `manifest.json` и перечисленные в нём XML из выбранного каталога. Сверит SHA-256 файлов и за одну транзакцию запишет пакет в `stg.batches`, а исходный XML целиком в `stg.documents`.
2. `dbt_build` выполнит `dbt build`. Представление `stg.paper_entries` разберёт Atom на статьи. Из записей текущего пакета модель обновит `ods.arxiv_papers`, затем snapshot запишет изменения в `dds.arxiv_paper_history`. dbt запускает тесты по ходу сборки.
3. `mark_complete` заполнит `built_at` после успешной сборки. Airflow выполняет один запуск этого DAG за раз. У задач чтения и отметки есть одна повторная попытка.

Из четвёртого семинара взяли Compose с LocalExecutor, отдельное окружение dbt и список зависимостей, последовательность загрузки и отметки, макрос имён схем, snapshot и проверку пересечения интервалов. Вместо объектного хранилища читаем локальные Atom-файлы. В ODS сравниваем номера версий arXiv. [Семинар на использованной ревизии](https://github.com/boyar-vd/HSE_DE_2026/tree/e1e9fd74c51e66224f0577b21872dcb4899bb3ba/lesson_4) · [DAG](dags/arxiv_etl.py) · [Граф из Airflow](evidence/arxiv_etl.dot)

| Где | Одна строка | Что храним и как обновляем |
|---|---|---|
| `stg.batches` | Пакет, PK `batch_id text` | `observed_at timestamptz` из манифеста, `manifest_sha256 text`, `loaded_at` и `built_at timestamptz`. Последнее поле заполняем при первом успехе. |
| `stg.documents` | XML-файл, PK `(batch_id, document_name)`, оба `text` | `payload text` содержит исходный XML. `batch_id` ссылается на пакет. Повтор пакета сверяет манифест и входные файлы. |
| `stg.paper_entries` | Элемент Atom `entry` в документе | Представление по XML. Сохраняет принадлежность к файлу и пакету, время наблюдения и поля статьи. Две одинаковые записи видны отдельно, поэтому здесь можно обнаружить дубль. |
| `ods.arxiv_papers` | Статья, уникальный ключ `arxiv_id text` | Текущие метаданные плюс `source_batch_id text` и `observed_at timestamptz`. Обновляем строку, когда в пакете версия выше сохранённой. |
| `dds.arxiv_paper_history` | Наблюдавшаяся версия статьи | Поля ODS плюс технический ключ dbt `dbt_scd_id`, временные метки `dbt_updated_at`, `dbt_valid_from` и `dbt_valid_to`. Интервал полуоткрытый. У текущей версии `dbt_valid_to is null`. |

Поля статьи общие для представления, ODS и истории. Из Atom ID выделим `arxiv_id text` и `version integer`. Название, аннотация, основная категория и ссылка попадут в `title`, `abstract`, `primary_category`, `article_url` типа `text`. Авторы и все категории хранятся как `text[]` в `authors` и `categories`. `published_at` и `updated_at` имеют тип `timestamptz`. Метка `cs.IR` может быть дополнительной. [DDL](init/hw2.sql) · [Разбор XML](dbt/models/stg/paper_entries.sql)

**Граница инкремента** — один неизменяемый `batch_id`. Новые пакеты принимаем по возрастанию `observed_at`. Из одного пакета берём старшую версию каждой статьи. Изменяем ODS только при появлении новой статьи или более высокой версии. Опоздавшая v2 остаётся в STG, если в ODS уже v3. Пропуск статьи в очередном пакете означает, что для неё нет обновления. Её строка и открытый интервал сохраняются. [Модель ODS](dbt/models/ods/arxiv_papers.sql)

**История SCD2** показывает, когда мы увидели новое состояние. При смене версии snapshot закрывает предыдущую строку временем наблюдения пакета и открывает следующую с тем же временем. Если между двумя наблюдениями вышли v2 и v3, а в ODS попала сразу v3, в истории будут v1 и v3. [Snapshot](dbt/snapshots/arxiv_paper_history.sql)

При повторе того же пакета снова выполняются модели и тесты. Время первого успеха сохраняется. Если процесс остановился между записью в ODS и отметкой успеха, сначала повторим этот пакет, затем перейдём к следующему. У пакета с ошибкой входных данных сырой XML останется доступен для разбора. Исправленные данные можно подать отдельным пакетом с новым идентификатором.

## Как воспроизвести

Проверено на macOS с Podman, Compose и 5 ГиБ памяти у Podman machine. Понадобятся Python 3 и доступ к реестрам образов и PyPI при первой сборке. Команды выполним из корня ветки `hw_2`. Если локальная машина Podman остановлена, запустим её через `podman machine start`; для первой установки подойдёт `podman machine init --memory 5120`.

```sh
git switch hw_2
python3 scripts/init_env.py
hw2() { podman compose --env-file .env.hw2 -f compose.hw2.yml "$@"; }
podman build -t localhost/arxiv-hw2-airflow-dbt:2.11.0 .
hw2 up -d --no-build
hw2 ps
```

С Docker Compose вместо двух команд сборки и запуска подойдёт `docker compose --env-file .env.hw2 -f compose.hw2.yml up -d --build`. Для следующих команд заменим `podman compose` на `docker compose` в функции `hw2`.

Поднимутся PostgreSQL с данными (порт 15432), отдельный PostgreSQL для метаданных Airflow, scheduler и webserver (порт 18080). Одноразовый `airflow-init` подготовит метаданные и пользователя. Логин и пароль для UI находятся в локальном `.env.hw2` в полях `AIRFLOW_ADMIN_USER` и `AIRFLOW_ADMIN_PASSWORD`. Файл создаётся из [шаблона](.env.hw2.example) и исключён из Git. [Compose](compose.hw2.yml) · [Airflow UI](http://localhost:18080)

Откроем DAG `arxiv_etl`, включим его и выберем **Trigger DAG**. Параметр один — `batch_id`, имя каталога в [sample_data](sample_data). Запустим четыре раза в порядке из таблицы ниже, каждый раз дожидаясь завершения. Из терминала один запуск выглядит так:

```sh
hw2 exec -T airflow-scheduler airflow dags unpause arxiv_etl
hw2 exec -T airflow-scheduler airflow dags trigger arxiv_etl --conf '{"batch_id":"batch_001"}'
hw2 exec -T airflow-scheduler airflow dags list-runs -d arxiv_etl
```

После каждого запуска прочитаем реестр, исходные документы, разобранные записи, ODS и историю одной командой. Запросы также выводят число уникальных статей и проблемный ключ при дубле. [SQL для проверки](sql/check.sql)

```sh
hw2 exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < sql/check.sql
```

## Результаты четырёх запусков

| Вход | Что пришло | DAG | Строк в ODS / уникальных статей | Строк в DDS / актуальных |
|---|---|---|---:|---:|
| `batch_001` | A v1, B v3 | success | 2 / 2 | 2 / 2 |
| `batch_002` | A v2, B v2, C v1 | success | 3 / 3 | 4 / 3 |
| `batch_002` повторно | Те же байты и манифест | success | 3 / 3 | 4 / 3 |
| `batch_bad` | Вторая копия A v2 | failed | 3 / 3 | 4 / 3 |

У статьи A (`2510.90001`) аннотация изменилась с «Учебная статья A. Исходная аннотация.» на «Учебная статья A. Уточнена методика оценки.». Первая версия действовала с 1 ноября 12:00 до 2 ноября 12:00 UTC, вторая открыта со 2 ноября 12:00 UTC. У статьи B осталась v3. При повторе совпали контрольные суммы всех строк четырёх таблиц, включая исходные XML, интервалы и отметку первого успеха. [Состояние после каждого запуска](evidence/runs.json) · [Вывод SQL](evidence/sql-results.txt)

Проверки dbt ищут дубли `(batch_id, arxiv_id, version)`, пустые обязательные поля, нарушения отбора по категории и месяцу, несогласованные даты, пересечения интервалов и расхождения открытой версии с ODS. На первых трёх запусках сборка прошла. В четвёртом тест `duplicate_revision` нашёл две записи `(batch_bad, 2510.90001, 2)`. Задача `dbt_build` упала, dbt пропустил обновление ODS и DDS, у пакета остался `built_at = NULL`. [Логи задач](evidence/task-logs.txt) · [Тесты dbt](dbt/data_tests)
