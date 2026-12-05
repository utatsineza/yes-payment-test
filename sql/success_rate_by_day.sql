-- Payment success rate by day (mock data).
-- Success = a payment that reached 'succeeded' (refunded payments were successful first).
-- Pending payments are excluded: they have no outcome yet and would distort the rate.
SELECT
    date(created_at) AS day,
    SUM(CASE WHEN status IN ('succeeded', 'refunded') THEN 1 ELSE 0 END) AS succeeded,
    SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END)                  AS failed,
    ROUND(
        100.0 * SUM(CASE WHEN status IN ('succeeded', 'refunded') THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN status IN ('succeeded', 'refunded', 'failed') THEN 1 ELSE 0 END), 0),
        1
    ) AS success_rate_pct
FROM payments
GROUP BY date(created_at)
ORDER BY day;
