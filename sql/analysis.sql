SELECT (SELECT COUNT(*) FROM suppliers) AS suppliers,
       (SELECT COUNT(*) FROM orders) AS orders,
       (SELECT COUNT(*) FROM shipments) AS shipments;

SELECT s.city, ROUND(AVG(sh.days_late), 2) AS avg_days_late
FROM shipments sh
JOIN orders o USING (order_id)
JOIN suppliers s USING (supplier_id)
GROUP BY s.city
ORDER BY avg_days_late DESC;

SELECT DATE_TRUNC('month', o.order_date) AS month,
       ROUND(100.0 * AVG((sh.days_late = 0)::int), 1) AS on_time_percent
FROM orders o
JOIN shipments sh USING (order_id)
GROUP BY month
ORDER BY month;

SELECT s.name, SUM(o.quantity) AS total_quantity
FROM orders o
JOIN suppliers s USING (supplier_id)
GROUP BY s.supplier_id, s.name
ORDER BY total_quantity DESC
LIMIT 5;

SELECT s.city, s.name, ROUND(AVG(sh.days_late), 2) AS avg_days_late,
       RANK() OVER (PARTITION BY s.city ORDER BY AVG(sh.days_late) DESC) AS delay_rank
FROM shipments sh
JOIN orders o USING (order_id)
JOIN suppliers s USING (supplier_id)
GROUP BY s.city, s.supplier_id, s.name
ORDER BY s.city, delay_rank;
