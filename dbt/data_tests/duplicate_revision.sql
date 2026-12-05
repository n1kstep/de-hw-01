{{ config(store_failures=true) }}
select batch_id, arxiv_id, version, count(*) as occurrences
from {{ ref('paper_entries') }}
where batch_id = '{{ env_var("BATCH_ID") }}'
group by batch_id, arxiv_id, version
having count(*) > 1
