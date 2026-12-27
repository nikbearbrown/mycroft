-- The machine never resolves an exception.
select * from {{ ref('exception_queue') }} where status <> 'unreviewed'
