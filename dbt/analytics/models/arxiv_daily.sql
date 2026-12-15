{{ config(schema='dm', unique_key='published_date') }}

select published_date,
       count(*) as papers_count,
       count(*) filter (where cardinality(categories) = 1) as ir_only,
       count(*) filter (where 'cs.AI' = any(categories)) as cs_ai,
       count(*) filter (where 'cs.CL' = any(categories)) as cs_cl,
       count(*) filter (where 'cs.LG' = any(categories)) as cs_lg,
       count(*) filter (where 'cs.CV' = any(categories)) as cs_cv,
       sum(authors_count) as authors_count
from {{ ref('arxiv_papers') }}
{% if is_incremental() %}
where published_date in (
    select published_date
    from {{ ref('arxiv_papers') }}
    where source_batch_id = '{{ env_var("BATCH_ID") }}'
)
{% endif %}
group by published_date
