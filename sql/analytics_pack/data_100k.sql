
BEGIN;

-- Постоянная таблица
CREATE TABLE IF NOT EXISTS ads_load_errors (
    batch_id BIGINT NOT NULL,
    source_row BIGINT NOT NULL,
    error_reason TEXT NOT NULL,
    seller_id BIGINT,
    category_id BIGINT,
    title TEXT,
    price NUMERIC,
    status TEXT,
    logged_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Временная таблица
CREATE TEMP TABLE ads_load_stage (
    source_row BIGINT,
    seller_id BIGINT,
    category_id BIGINT,
    title TEXT,
    description TEXT,
    price NUMERIC,
    status TEXT,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ
) ON COMMIT DROP;

-- Генерируем 100 000 записей.
INSERT INTO ads_load_stage
SELECT
    g,
    1 + ((g * 17) % 1200),
    c.category_id,
    'Нагрузочное объявление №' || g,
    'Синтетическая запись для EXPLAIN ANALYZE и эксперимента с индексами.',
    (500 + ((g * 137) % 250000))::NUMERIC,
    CASE
        WHEN g % 10 = 0 THEN 'sold'
        WHEN g % 9 = 0 THEN 'hidden'
        WHEN g % 8 = 0 THEN 'reserved'
        ELSE 'active'
    END,
    NOW() - ((g % 1095) || ' days')::INTERVAL,
    NOW() - ((g % 90) || ' days')::INTERVAL
FROM GENERATE_SERIES(1, 100000) AS g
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

-- Добавляем одну тестовую некорректную запись
INSERT INTO ads_load_stage (
    source_row,
    seller_id,
    category_id,
    title,
    description,
    price,
    status,
    created_at,
    updated_at
)
VALUES (
    100001,
    999999,
    999999,
    '',
    'Тестовая некорректная запись',
    -100,
    'unknown',
    NOW(),
    NOW()
);

-- Проверка данных
CREATE TEMP TABLE ads_load_checked ON COMMIT DROP AS
SELECT
    s.*,
    CONCAT_WS(
        '; ',
        CASE
            WHEN s.seller_id IS NULL THEN 'Не указан продавец'
            WHEN NOT EXISTS (
                SELECT 1 FROM users u
                WHERE u.user_id = s.seller_id
            ) THEN 'Продавец не существует'
        END,
        CASE
            WHEN s.category_id IS NULL THEN 'Не указана категория'
            WHEN NOT EXISTS (
                SELECT 1 FROM categories c
                WHERE c.category_id = s.category_id
            ) THEN 'Категория не существует'
        END,
        CASE
            WHEN s.title IS NULL OR BTRIM(s.title) = ''
                THEN 'Пустое название'
            WHEN CHAR_LENGTH(s.title) > 150
                THEN 'Название длиннее 150 символов'
        END,
        CASE
            WHEN s.description IS NULL
                 OR BTRIM(s.description) = ''
                THEN 'Пустое описание'
        END,
        CASE
            WHEN s.price IS NULL OR s.price < 0
                THEN 'Цена отсутствует или отрицательная'
            WHEN s.price >= 10000000000
                THEN 'Цена превышает допустимую точность NUMERIC(12,2)'
        END,
        CASE
            WHEN s.status IS NULL
                 OR s.status NOT IN (
                     'active', 'reserved', 'hidden', 'sold'
                 )
                THEN 'Недопустимый статус'
        END,
        CASE
            WHEN s.created_at IS NULL THEN 'Не указана дата создания'
            WHEN s.updated_at IS NULL THEN 'Не указана дата обновления'
        END
    ) AS error_reason
FROM ads_load_stage s;

-- Сохраняем отклонённые записи в журнале
INSERT INTO ads_load_errors (
    batch_id,
    source_row,
    error_reason,
    seller_id,
    category_id,
    title,
    price,
    status
)
SELECT
    TXID_CURRENT(),
    source_row,
    error_reason,
    seller_id,
    category_id,
    title,
    price,
    status
FROM ads_load_checked
WHERE error_reason <> '';

-- загружаем корректные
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
    seller_id,
    category_id,
    title,
    description,
    price::NUMERIC(12,2),
    status,
    created_at,
    updated_at
FROM ads_load_checked
WHERE error_reason = '';


ANALYZE ads;

-- Итоговая статистика
SELECT
    COUNT(*) AS total_checked,
    COUNT(*) FILTER (
        WHERE error_reason = ''
    ) AS valid_records,
    COUNT(*) FILTER (
        WHERE error_reason <> ''
    ) AS rejected_records
FROM ads_load_checked;

COMMIT;

SELECT
    source_row,
    error_reason,
    seller_id,
    category_id,
    price,
    status
FROM ads_load_errors
ORDER BY logged_at DESC, source_row DESC
LIMIT 20;
