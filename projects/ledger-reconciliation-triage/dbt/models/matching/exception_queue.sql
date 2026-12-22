-- The exception queue: every unmatched item, one row each, status 'unreviewed'.
-- both_mismatch is assigned only on hard evidence: the same txn_id and amount exist in the GL
-- but on a non-control account. Weaker pairings are left to the near-match step (Splink).
with wrong_account as (
    select u.txn_id, min(g.entry_id) as entry_id
    from {{ ref('int_unmatched_subledger') }} u
    join {{ ref('stg_gl') }} g
      on g.txn_id = u.txn_id and g.amount = u.amount and not g.is_control_account
    group by u.txn_id
),
sl_items as (
    select
        case when w.entry_id is null then 'subledger_only' else 'both_mismatch' end as side,
        u.txn_id      as subledger_txn_id,
        w.entry_id    as gl_entry_id,
        u.amount      as amount_difference,
        u.period
    from {{ ref('int_unmatched_subledger') }} u
    left join wrong_account w using (txn_id)
),
gl_items as (
    select
        'gl_only'     as side,
        null          as subledger_txn_id,
        g.entry_id    as gl_entry_id,
        -g.amount     as amount_difference,
        g.period
    from {{ ref('int_unmatched_gl_control') }} g
)
select
    side || '|SL:' || coalesce(subledger_txn_id, '') || '|GL:' || coalesce(gl_entry_id, '') as exception_key,
    side, subledger_txn_id, gl_entry_id, amount_difference, period,
    'unreviewed' as status
from (select * from sl_items union all select * from gl_items)
