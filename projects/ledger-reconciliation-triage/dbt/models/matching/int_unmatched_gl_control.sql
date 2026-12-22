-- Control-account GL entries with no exact subledger match.
select g.*
from {{ ref('stg_gl') }} g
left join {{ ref('int_exact_matches') }} m using (entry_id)
where g.is_control_account and m.entry_id is null
