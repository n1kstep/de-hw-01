with entries as (
    select d.batch_id, d.document_name, b.observed_at, x.*
    from {{ source('stg', 'documents') }} d
    join {{ source('stg', 'batches') }} b using (batch_id)
    cross join lateral xmltable(
        xmlnamespaces('http://www.w3.org/2005/Atom' as a, 'http://arxiv.org/schemas/atom' as arxiv),
        '/a:feed/a:entry' passing xmlparse(document d.payload)
        columns atom_id text path 'a:id',
                title text path 'normalize-space(a:title)',
                abstract text path 'normalize-space(a:summary)',
                primary_category text path 'arxiv:primary_category/@term',
                published_at timestamptz path 'a:published',
                updated_at timestamptz path 'a:updated',
                article_url text path 'a:link[@rel="alternate"]/@href',
                entry xml path '.'
    ) x
)
select batch_id, document_name, observed_at,
       substring(atom_id from '/abs/([0-9]{4}\.[0-9]{4,5})v[1-9][0-9]*$') as arxiv_id,
       substring(atom_id from 'v([1-9][0-9]*)$')::integer as version,
       title, abstract,
       array(select author from xmltable(xmlnamespaces('http://www.w3.org/2005/Atom' as a),
             '/a:entry/a:author/a:name' passing entry columns pos for ordinality, author text path '.') a
             order by pos) as authors,
       primary_category,
       array(select category from xmltable(xmlnamespaces('http://www.w3.org/2005/Atom' as a),
             '/a:entry/a:category' passing entry columns pos for ordinality, category text path '@term') c
             order by pos) as categories,
       published_at, updated_at, article_url
from entries
