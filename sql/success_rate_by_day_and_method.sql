-- Same metric, split by payment method, to spot where failures concentrate.
SELECT
    date(created_at) AS day,
    method,
    SUM(CASE WHEN status IN ('succeeded', 'refunded') THEN 1 ELSE 0 END) AS succeeded,
    SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END)                  AS failed,
    ROUND(
        100.0 * SUM(CASE WHEN status IN ('succeeded', 'refunded') THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN status IN ('succeeded', 'refunded', 'failed') THEN 1 ELSE 0 END), 0),
        1
    ) AS success_rate_pct
FROM payments
GROUP BY date(created_at), method
ORDER BY day, method;
