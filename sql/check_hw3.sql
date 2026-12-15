select batch_id, built_at from stg.batches order by batch_id;
select source_batch_id, count(*) as papers, count(distinct published_date) as days
from ods.arxiv_papers group by source_batch_id order by source_batch_id;

select * from dm.arxiv_daily order by published_date;

select count(*) as days, count(distinct published_date) as unique_days, sum(papers_count) as papers,
       sum(ir_only) as ir_only, sum(authors_count) as authors_count
from dm.arxiv_daily;

select start_date, sum(papers_count) as papers,
       round(sum(authors_count)::numeric / sum(papers_count), 2) as authors_per_paper,
       round(100.0 * sum(ir_only) / sum(papers_count), 1) as ir_only_pct,
       sum(cs_ai) as ai, sum(cs_cl) as cl, sum(cs_lg) as lg, sum(cs_cv) as cv
from dm.arxiv_daily
cross join (values (date '2025-10-01'), (date '2025-10-24')) as periods(start_date)
where published_date >= start_date and published_date < date '2025-11-01'
group by start_date order by start_date;

select xmin::text as transaction_id, min(published_date) as first_day,
       max(published_date) as last_day, count(*) as days
from dm.arxiv_daily
group by xmin::text
order by first_day;
