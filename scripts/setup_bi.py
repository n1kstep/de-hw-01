import json
import os
from urllib.parse import quote_plus

from superset import db, security_manager
from superset.app import create_app

TITLE = "arXiv · Информационный поиск"
SLUG = "arxiv-ir"
NUMBERS = [
    ("papers", "Статей за период", "sum(papers_count)", ",.0f"),
    ("authors", "Авторов на статью", "sum(authors_count)::numeric / nullif(sum(papers_count), 0)", ".2f"),
    ("ir_share", "Доля статей только с cs.IR", "sum(ir_only)::numeric / nullif(sum(papers_count), 0)", ".1%"),
]
CATEGORIES_SQL = """
    select published_date, category, papers
    from dm.arxiv_daily
    cross join lateral (values
        ('cs.AI', cs_ai), ('cs.CL', cs_cl), ('cs.LG', cs_lg), ('cs.CV', cs_cv)
    ) as counts(category, papers)
"""


def make_dataset(database, admin, name, metrics, sql=None):
    from superset.connectors.sqla.models import SqlaTable, SqlMetric

    dataset = SqlaTable(database=database, schema="dm", table_name=name, owners=[admin], sql=sql)
    db.session.add(dataset)
    db.session.flush()
    dataset.fetch_metadata()
    dataset.main_dttm_col = "published_date"
    for key, label, expression, fmt in metrics:
        db.session.add(SqlMetric(table=dataset, metric_name=key, verbose_name=label,
                                 expression=expression, d3format=fmt))
    return dataset


def make_charts(daily, categories, admin):
    from superset.models.slice import Slice

    def chart(dataset, title, kind, **options):
        params = {
            "datasource": f"{dataset.id}__table", "viz_type": kind,
            "granularity_sqla": "published_date", "time_range": "No filter",
            "adhoc_filters": [], "groupby": [], "showLegend": False, "y_axis_format": ",.0f",
            **options,
        }
        return Slice(slice_name=title, datasource_id=dataset.id, datasource_type="table",
                     owners=[admin], viz_type=kind, params=json.dumps(params))

    charts = [
        chart(daily, title, "big_number_total", metric=key, y_axis_format=fmt)
        for key, title, _, fmt in NUMBERS
    ]
    line = dict(x_axis="published_date", time_grain_sqla="P1D", x_axis_time_format="%d.%m",
                zoomable=False, showTooltipTotal=False, markerEnabled=True)
    charts.append(chart(daily, "Статьи по дате первой подачи", "echarts_timeseries_line",
                        metrics=["papers"], area=True, opacity=0.12, **line))
    charts.append(chart(categories, "Статьи по дням и меткам", "echarts_timeseries_line",
                        metrics=["total"], groupby=["category"], showLegend=True, **line))
    charts.append(chart(categories, "Статей с каждой меткой за период", "echarts_timeseries_bar",
                        metrics=["total"], x_axis="category", order_desc=True, show_value=True))
    db.session.add_all(charts)
    db.session.flush()
    return charts


def layout(charts):
    positions = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": {"id": "ROOT_ID", "type": "ROOT", "children": ["GRID_ID"]},
        "GRID_ID": {"id": "GRID_ID", "type": "GRID", "children": [], "parents": ["ROOT_ID"]},
        "HEADER_ID": {"id": "HEADER_ID", "type": "HEADER", "meta": {"text": TITLE}},
    }
    rows = [(charts[:3], 18), (charts[3:4], 31), (charts[4:], 36)]
    for i, (items, height) in enumerate(rows, 1):
        row = f"ROW-{i}"
        positions["GRID_ID"]["children"].append(row)
        positions[row] = {
            "id": row, "type": "ROW", "parents": ["ROOT_ID", "GRID_ID"],
            "children": [f"CHART-{c.id}" for c in items], "meta": {"background": "BACKGROUND_TRANSPARENT"},
        }
        for chart in items:
            key = f"CHART-{chart.id}"
            positions[key] = {
                "id": key, "type": "CHART", "children": [], "parents": ["ROOT_ID", "GRID_ID", row],
                "meta": {"chartId": chart.id, "sliceName": chart.slice_name,
                         "uuid": str(chart.uuid), "width": 12 // len(items), "height": height},
            }
    return positions


def main():
    from superset.models.core import Database
    from superset.models.dashboard import Dashboard

    if db.session.query(Dashboard).filter_by(slug=SLUG).first():
        return

    username = os.environ["SUPERSET_ADMIN_USERNAME"]
    admin = security_manager.find_user(username=username)
    if not admin:
        admin = security_manager.add_user(
            username=username, first_name="BI", last_name="Admin", email="admin@example.org",
            role=security_manager.find_role("Admin"), password=os.environ["SUPERSET_ADMIN_PASSWORD"],
        )

    database = Database(database_name="arXiv", expose_in_sqllab=True)
    password = quote_plus(os.environ["BI_PASSWORD"])
    database.sqlalchemy_uri = f"postgresql+psycopg2://bi_reader:{password}@postgres:5432/{os.environ['POSTGRES_DB']}"
    db.session.add(database)
    daily = make_dataset(database, admin, "arxiv_daily", NUMBERS)
    categories = make_dataset(database, admin, "arxiv_categories",
                              [("total", "Статьи", "sum(papers)", ",.0f")], CATEGORIES_SQL)
    charts = make_charts(daily, categories, admin)

    period = "2025-10-01 : 2025-11-01"
    filters = [{
        "id": "NATIVE_FILTER-period", "name": "Период", "filterType": "filter_time",
        "targets": [{}], "scope": {"rootPath": ["ROOT_ID"], "excluded": []},
        "cascadeParentIds": [], "controlValues": {}, "type": "NATIVE_FILTER",
        "defaultDataMask": {"extraFormData": {"time_range": period},
                            "filterState": {"value": period}, "ownState": {}},
    }]
    dashboard = Dashboard(dashboard_title=TITLE, slug=SLUG, published=True, owners=[admin],
                          slices=charts, position_json=json.dumps(layout(charts)),
                          json_metadata=json.dumps({"native_filter_configuration": filters,
                                                    "color_scheme": "supersetColors"}))
    db.session.add(dashboard)
    db.session.commit()


if __name__ == "__main__":
    with create_app().app_context():
        main()
