{{ config(
    schema='ods',
    unique_key='arxiv_id',
    indexes=[{'columns': ['arxiv_id'], 'unique': true}],
    post_hook="
        insert into stg.batches (batch_id)
        select distinct source_batch_id from {{ this }}
        on conflict do nothing
    "
) }}

select arxiv_id, published_date, string_to_array(categories, '|') as categories,
       authors_count, batch_id as source_batch_id
from {{ ref('arxiv_seed') }}
where batch_id = '{{ env_var("BATCH_ID") }}'
