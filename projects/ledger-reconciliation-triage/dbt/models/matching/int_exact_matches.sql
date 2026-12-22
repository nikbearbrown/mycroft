-- Step 4, deterministic: same transaction id, same amount, same period, on the control account.
-- One-to-one: if two GL entries carry the same txn_id, only the earliest entry matches;
-- the later one stays unmatched (Chapter 7 calls that a duplicate, and a human decides).
with candidates as (
    select
        s.txn_id,
        g.entry_id,
        s.amount,
        row_number() over (partition by s.txn_id order by g.entry_id) as rn
    from {{ ref('stg_subledger') }} s
    join {{ ref('stg_gl') }} g
      on  g.txn_id = s.txn_id
      and g.amount = s.amount
      and g.period = s.period
      and g.is_control_account
)
select txn_id, entry_id, amount
from candidates
where rn = 1
