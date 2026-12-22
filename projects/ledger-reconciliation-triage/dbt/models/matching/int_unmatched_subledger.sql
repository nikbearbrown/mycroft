select s.*
from {{ ref('stg_subledger') }} s
left join {{ ref('int_exact_matches') }} m using (txn_id)
where m.txn_id is null
