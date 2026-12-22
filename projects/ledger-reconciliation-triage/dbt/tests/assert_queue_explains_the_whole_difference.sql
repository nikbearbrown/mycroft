-- The reconciliation identity: the exception queue must account for every dollar of
-- (subledger total - GL control-account total). Returns a row if it does not.
select difference, explained
from (
    select
        (select sum(amount) from {{ ref('stg_subledger') }})
          - (select sum(amount) from {{ ref('stg_gl') }} where is_control_account) as difference,
        (select sum(amount_difference) from {{ ref('exception_queue') }})          as explained
)
where difference <> explained
