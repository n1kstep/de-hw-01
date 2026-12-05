select batch_id, arxiv_id, version from {{ ref('paper_entries') }}
where batch_id = '{{ env_var("BATCH_ID") }}'
  and (arxiv_id is null or version is null or coalesce(title, '') = ''
       or coalesce(abstract, '') = '' or cardinality(authors) = 0
       or not ('cs.IR' = any(categories)) or primary_category is null
       or published_at is null or updated_at is null or updated_at < published_at
       or published_at < timestamptz '2025-10-01 00:00 UTC'
       or published_at >= timestamptz '2025-11-01 00:00 UTC')
