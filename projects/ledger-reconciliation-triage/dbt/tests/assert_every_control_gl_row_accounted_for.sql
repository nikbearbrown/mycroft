-- Fails unless matched + unmatched = total control-account GL rows.
select total, matched, unmatched
from (
    select
        (select count(*) from {{ ref('stg_gl') }} where is_control_account) as total,
        (select count(*) from {{ ref('int_exact_matches') }})               as matched,
        (select count(*) from {{ ref('int_unmatched_gl_control') }})        as unmatched
)
where matched + unmatched <> total
