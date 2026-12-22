-- One row per validated GL entry, flagged by whether it sits on the AR control account.
select
    g.entry_id,
    g.account,
    g.account = m.control_account       as is_control_account,
    cast(g.posting_date as date)        as posting_date,
    g.period,
    cast(g.amount as decimal(15, 2))    as amount,
    g.description,
    g.journal_ref,
    g.txn_id
from {{ source('recon', 'gl') }} g
cross join {{ source('recon', 'run_meta') }} m
