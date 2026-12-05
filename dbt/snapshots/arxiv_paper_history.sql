{% snapshot arxiv_paper_history %}
{{ config(target_schema='dds', unique_key='arxiv_id', strategy='check',
          check_cols=['version'], updated_at='observed_at', invalidate_hard_deletes=false) }}
select * from {{ ref('arxiv_papers') }}
{% endsnapshot %}
