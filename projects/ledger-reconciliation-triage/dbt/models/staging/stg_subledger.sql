-- One row per validated subledger transaction.
select
    txn_id,
    customer_id,
    invoice_id,
    cast(posting_date as date)          as posting_date,
    period,
    cast(amount as decimal(15, 2))      as amount,
    description
from {{ source('recon', 'subledger') }}
