-- Q1. Активные объявления и ценовые показатели по категориям.
SELECT * FROM v_active_ads_by_category ORDER BY active_ads_count DESC,category_name;

-- Q2. Число сделок по продавцам с разбивкой по статусу.
SELECT u.user_id,COALESCE(p.display_name,u.email) seller,
 COUNT(d.deal_id) total_deals,
 COUNT(d.deal_id) FILTER(WHERE d.status='completed') completed_deals,
 COUNT(d.deal_id) FILTER(WHERE d.status='cancelled') cancelled_deals
FROM users u LEFT JOIN user_profiles p ON p.user_id=u.user_id
LEFT JOIN ads a ON a.seller_id=u.user_id LEFT JOIN deals d ON d.ad_id=a.ad_id
GROUP BY u.user_id,p.display_name,u.email ORDER BY completed_deals DESC,total_deals DESC LIMIT 20;

-- Q3. Средняя и медианная цена завершённых сделок по категориям.
SELECT c.name category,COUNT(d.deal_id) completed_deals,
 ROUND(AVG(d.deal_price),2) avg_sold_price,
 percentile_cont(0.5) WITHIN GROUP(ORDER BY d.deal_price) median_sold_price
FROM categories c JOIN ads a ON a.category_id=c.category_id
JOIN deals d ON d.ad_id=a.ad_id WHERE d.status='completed'
GROUP BY c.category_id, c.name
HAVING COUNT(d.deal_id) >= 3
ORDER BY avg_sold_price DESC;

-- Q4. Объявления, ни разу не добавленные в избранное.
SELECT a.ad_id,a.title,a.price,a.created_at FROM ads a
WHERE NOT EXISTS(SELECT 1 FROM favorites f WHERE f.ad_id=a.ad_id)
ORDER BY a.created_at DESC;

-- Q5. Среднее и медианное время завершения сделки по категориям.
WITH completed AS (
 SELECT d.deal_id,a.category_id,EXTRACT(EPOCH FROM(d.completed_at-d.created_at))/3600.0 hours_to_complete
 FROM deals d JOIN ads a ON a.ad_id=d.ad_id
 WHERE d.status='completed' AND d.completed_at IS NOT NULL
), metrics AS (
 SELECT category_id,COUNT(*) completed_count,AVG(hours_to_complete) avg_hours,
 percentile_cont(0.5) WITHIN GROUP(ORDER BY hours_to_complete) median_hours
 FROM completed GROUP BY category_id
)
SELECT c.name category,m.completed_count,ROUND(m.avg_hours::numeric,2) average_hours,
 ROUND(m.median_hours::numeric,2) median_hours
FROM metrics m JOIN categories c ON c.category_id=m.category_id ORDER BY average_hours;

-- Q6. Рейтинг продавцов: сделки, отзывы и оконная функция RANK.
WITH seller_stats AS (
 SELECT a.seller_id,
 COUNT(DISTINCT d.deal_id) FILTER(WHERE d.status='completed') completed_deals,
 AVG(r.rating)::numeric avg_rating,COUNT(DISTINCT r.review_id) review_count
 FROM ads a LEFT JOIN deals d ON d.ad_id=a.ad_id
 LEFT JOIN reviews r ON r.deal_id=d.deal_id AND r.author_id=d.buyer_id GROUP BY a.seller_id
)
SELECT s.seller_id,COALESCE(p.display_name,u.email) seller,s.completed_deals,
 ROUND(s.avg_rating,2) average_rating,s.review_count,
 RANK() OVER(ORDER BY s.completed_deals DESC,s.avg_rating DESC NULLS LAST) seller_rank
FROM seller_stats s JOIN users u ON u.user_id=s.seller_id
LEFT JOIN user_profiles p ON p.user_id=u.user_id ORDER BY seller_rank,seller;

-- Q7. Помесячная динамика создания/завершения сделок и накопительный итог.
WITH monthly AS (
 SELECT date_trunc('month',created_at)::date month_start,COUNT(*) created_deals,
 COUNT(*) FILTER(WHERE status='completed') completed_deals
 FROM deals GROUP BY date_trunc('month',created_at)::date
)
SELECT month_start,created_deals,completed_deals,
 LAG(created_deals) OVER(ORDER BY month_start) previous_month_created,
 LAG(completed_deals) OVER(ORDER BY month_start) previous_month_completed,
 SUM(completed_deals) OVER(ORDER BY month_start) cumulative_completed
FROM monthly ORDER BY month_start;

-- Q8. Воронка продавца: объявления -> чаты -> сделки -> завершения.
WITH ac AS (SELECT seller_id,COUNT(*) ads_count FROM ads GROUP BY seller_id),
cc AS (SELECT a.seller_id,COUNT(DISTINCT ch.chat_id) chats_count
      FROM ads a LEFT JOIN chats ch ON ch.ad_id=a.ad_id GROUP BY a.seller_id),
dc AS (SELECT a.seller_id,COUNT(d.deal_id) deals_count,
      COUNT(d.deal_id) FILTER(WHERE d.status='completed') completed_count
      FROM ads a LEFT JOIN deals d ON d.ad_id=a.ad_id GROUP BY a.seller_id)
SELECT u.user_id seller_id,COALESCE(p.display_name,u.email) seller,
 ac.ads_count,cc.chats_count,dc.deals_count,dc.completed_count,
 ROUND(100.0*cc.chats_count/NULLIF(ac.ads_count,0),2) chats_per_ad_pct,
 ROUND(100.0*dc.completed_count/NULLIF(dc.deals_count,0),2) completion_pct
FROM users u JOIN ac ON ac.seller_id=u.user_id JOIN cc ON cc.seller_id=u.user_id
JOIN dc ON dc.seller_id=u.user_id LEFT JOIN user_profiles p ON p.user_id=u.user_id
ORDER BY dc.completed_count DESC,ac.ads_count DESC LIMIT 25;
