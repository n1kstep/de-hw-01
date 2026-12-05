create schema stg;
create schema ods;
create schema dds;

create table stg.batches (
    batch_id text primary key,
    observed_at timestamptz not null unique,
    manifest_sha256 text not null,
    loaded_at timestamptz not null default clock_timestamp(),
    built_at timestamptz
);

create table stg.documents (
    batch_id text not null references stg.batches(batch_id),
    document_name text not null,
    payload text not null,
    primary key (batch_id, document_name)
);
