\pset pager off
select batch_id, observed_at, built_at from stg.batches order by observed_at;
select batch_id, document_name, octet_length(payload) as bytes
from stg.documents order by batch_id, document_name;
select batch_id, arxiv_id, version from stg.paper_entries order by 1,2,3;
select arxiv_id, version, source_batch_id, abstract from ods.arxiv_papers order by 1;
select arxiv_id, version, abstract, dbt_valid_from, dbt_valid_to,
       dbt_valid_to is null as is_current
from dds.arxiv_paper_history order by arxiv_id, dbt_valid_from;

select count(*) as rows, count(distinct arxiv_id) as unique_ids from ods.arxiv_papers;
select count(*) as versions, count(*) filter (where dbt_valid_to is null) as current_versions
from dds.arxiv_paper_history;
select batch_id, arxiv_id, version, count(*) as occurrences
from stg.paper_entries group by 1,2,3 having count(*) > 1;
