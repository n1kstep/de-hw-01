with expected as (
    select published_date, count(distinct arxiv_id) as papers_count
    from {{ ref('arxiv_papers') }}
    group by published_date
)
select published_date, e.papers_count as expected, d.papers_count as actual
from expected e
full join {{ ref('arxiv_daily') }} d using (published_date)
where e.papers_count is distinct from d.papers_count
