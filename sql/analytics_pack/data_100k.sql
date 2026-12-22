BEGIN;

INSERT INTO ads (
    seller_id,
    category_id,
    title,
    description,
    price,
    status,
    created_at,
    updated_at
)
SELECT
    1 + ((g * 17) % 1200),
    c.category_id,
    'Нагрузочное объявление №' || g,
    'Синтетическая запись для EXPLAIN ANALYZE и эксперимента с индексами.',
    (500 + ((g * 137) % 250000))::numeric(12, 2),
    CASE
        WHEN g % 10 = 0 THEN 'sold'
        WHEN g % 9 = 0 THEN 'hidden'
        WHEN g % 8 = 0 THEN 'reserved'
        ELSE 'active'
    END,
    NOW() - ((g % 1095) || ' days')::interval,
    NOW() - ((g % 90) || ' days')::interval
FROM generate_series(1, 100000) AS g
JOIN categories AS c
    ON LOWER(c.name) = LOWER(
        (ARRAY[
            'Электроника',
            'Спорт',
            'Для дома',
            'Одежда',
            'Транспорт',
            'Книги',
            'Хобби',
            'Детские товары',
            'Красота',
            'Другое'
        ])[1 + ((g * 7) % 10)]
    );

COMMIT;

ANALYZE ads;
