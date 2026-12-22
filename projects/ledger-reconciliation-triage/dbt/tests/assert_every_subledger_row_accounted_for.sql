-- Fails (returns a row) unless matched + unmatched = total subledger rows.
select total, matched, unmatched
from (
    select
        (select count(*) from {{ ref('stg_subledger') }})           as total,
        (select count(*) from {{ ref('int_exact_matches') }})       as matched,
        (select count(*) from {{ ref('int_unmatched_subledger') }}) as unmatched
)
where matched + unmatched <> total
