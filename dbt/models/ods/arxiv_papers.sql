{{ config(materialized='incremental', unique_key='arxiv_id', incremental_strategy='delete+insert',
          full_refresh=false, indexes=[{'columns': ['arxiv_id'], 'unique': true}]) }}

with incoming as (
    select distinct on (arxiv_id)
           arxiv_id, version, title, abstract, authors, primary_category, categories,
           published_at, updated_at, article_url, batch_id as source_batch_id, observed_at
    from {{ ref('paper_entries') }}
    where batch_id = '{{ env_var("BATCH_ID") }}'
    order by arxiv_id, version desc
)
select i.* from incoming i
{% if is_incremental() %}
left join {{ this }} p using (arxiv_id)
where p.arxiv_id is null or i.version > p.version
{% endif %}
