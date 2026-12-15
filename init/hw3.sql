create schema stg;
create schema ods;
create schema dm;

create table stg.batches (
    batch_id text primary key,
    built_at timestamptz
);

create table dm.arxiv_daily (
    published_date date primary key,
    papers_count integer not null,
    ir_only integer not null,
    cs_ai integer not null,
    cs_cl integer not null,
    cs_lg integer not null,
    cs_cv integer not null,
    authors_count integer not null
);
