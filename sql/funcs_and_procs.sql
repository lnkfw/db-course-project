CREATE OR REPLACE FUNCTION request_deal(
    p_ad_id BIGINT,
    p_buyer_id BIGINT
)
RETURNS BIGINT
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_seller_id BIGINT;
    v_ad_price NUMERIC(12, 2);
    v_ad_status VARCHAR(20);

    v_buyer_active BOOLEAN;
    v_seller_active BOOLEAN;
    v_has_active_deal BOOLEAN;

    v_deal_id BIGINT;
BEGIN
    IF p_ad_id IS NULL THEN
        RAISE EXCEPTION 'ID объявления обязателен'
            USING ERRCODE = 'DB001';
    END IF;

    IF p_buyer_id IS NULL THEN
        RAISE EXCEPTION 'ID покупателя обязателен'
            USING ERRCODE = 'DB002';
    END IF;

    SELECT seller_id, price, status
    INTO v_seller_id, v_ad_price, v_ad_status
    FROM ads
    WHERE ad_id = p_ad_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Объявление с ID % не найдено', p_ad_id
            USING ERRCODE = 'DB001';
    END IF;

    SELECT is_active
    INTO v_buyer_active
    FROM users
    WHERE user_id = p_buyer_id;

    IF NOT FOUND OR NOT v_buyer_active THEN
        RAISE EXCEPTION 'Покупатель не найден или неактивен'
            USING ERRCODE = 'DB002';
    END IF;

    IF p_buyer_id = v_seller_id THEN
        RAISE EXCEPTION 'Нельзя создать сделку по собственному объявлению'
            USING ERRCODE = 'DB003';
    END IF;

    SELECT is_active
    INTO v_seller_active
    FROM users
    WHERE user_id = v_seller_id;

    IF NOT FOUND OR NOT v_seller_active THEN
        RAISE EXCEPTION 'Продавец неактивен или не найден'
            USING ERRCODE = 'DB002';
    END IF;

    SELECT EXISTS (
        SELECT 1
        FROM deals
        WHERE ad_id = p_ad_id
          AND status IN ('pending', 'accepted')
    )
    INTO v_has_active_deal;

    IF v_has_active_deal THEN
        RAISE EXCEPTION 'По этому объявлению уже есть активная сделка'
            USING ERRCODE = 'DB004';
    END IF;

    IF v_ad_status <> 'active' THEN
        RAISE EXCEPTION 'Объявление недоступно для покупки'
            USING ERRCODE = 'DB001';
    END IF;

    PERFORM set_config('app.user_id', p_buyer_id::text, true);

    BEGIN
        INSERT INTO deals (ad_id, buyer_id, status, deal_price)
        VALUES (p_ad_id, p_buyer_id, 'pending', v_ad_price)
        RETURNING deal_id INTO v_deal_id;
    EXCEPTION
        WHEN unique_violation THEN
            RAISE EXCEPTION 'По этому объявлению уже есть активная сделка'
                USING ERRCODE = 'DB004';
    END;

    UPDATE ads
    SET status = 'reserved'
    WHERE ad_id = p_ad_id;

    RETURN v_deal_id;
END;
$$;