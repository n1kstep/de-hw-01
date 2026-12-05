with current_history as (
    select arxiv_id, min(version) as version, count(*) as n
    from {{ ref('arxiv_paper_history') }} where dbt_valid_to is null group by arxiv_id
)
select arxiv_id
from {{ ref('arxiv_papers') }} p full join current_history h using (arxiv_id)
where h.n is distinct from 1 or p.version is distinct from h.version
