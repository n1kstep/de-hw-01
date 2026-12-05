select a.arxiv_id from {{ ref('arxiv_paper_history') }} a
join {{ ref('arxiv_paper_history') }} b
  on a.arxiv_id = b.arxiv_id and a.dbt_scd_id < b.dbt_scd_id
where a.dbt_valid_from < coalesce(b.dbt_valid_to, 'infinity'::timestamptz)
  and b.dbt_valid_from < coalesce(a.dbt_valid_to, 'infinity'::timestamptz)
