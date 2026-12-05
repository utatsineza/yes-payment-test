-- Same success rate, but grouped by the day each payment COMPLETED (completed_at)
-- instead of the day it was created. Pending payments have no completion date, so they
-- are naturally left out.
SELECT
    date(completed_at) AS day,
    SUM(CASE WHEN status IN ('succeeded', 'refunded') THEN 1 ELSE 0 END) AS succeeded,
    SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END)                  AS failed,
    ROUND(
        100.0 * SUM(CASE WHEN status IN ('succeeded', 'refunded') THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0),
        1
    ) AS success_rate_pct
FROM payments
WHERE completed_at IS NOT NULL
GROUP BY date(completed_at)
ORDER BY day;
