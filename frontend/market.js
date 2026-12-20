const panel = document.querySelector("#market");
const content = panel.querySelector("#market-body");
const warning = panel.querySelector("[role=alert]");
panel.querySelector("button").onclick = () => panel.close();

function node(tag, text, cls = "") {
    const element = document.createElement(tag);
    element.className = cls;
    element.textContent = text;
    return element;
}

function showPanel(title, ...children) {
    details.close();
    warning.textContent = "";
    panel.querySelector("h2").textContent = title;
    content.replaceChildren(...children);
    if (!panel.open) panel.showModal();
    panel.scrollTop = 0;
}

async function marketRequest(path, method = "GET", data) {
    const headers = user ? authHeaders() : {};
    if (data) headers["Content-Type"] = "application/json";
    const r = await fetch("/api/v1/" + path, {method, headers, body: JSON.stringify(data)});
    if (r.status === 401) {
        panel.close();
        details.close();
        expireSession();
        throw new Error("Войдите снова");
    }
    if (r.status === 204) return;
    const value = await r.json();
    if (!r.ok) throw new Error(typeof value.detail === "string" ? value.detail : "Проверьте введённые данные");
    return value;
}

function runMarket(handler) {
    return async event => {
        event.preventDefault();
        const control = event.currentTarget;
        const button = event.submitter || control;
        if (control.dataset.busy) return;
        control.dataset.busy = "1";
        button.disabled = true;
        warning.textContent = "";
        try {
            await handler();
        } catch (err) {
            const message = err instanceof TypeError ? "Сервер недоступен. Попробуйте ещё раз." : err.message;
            if (panel.open) warning.textContent = message;
            else if (details.open) document.querySelector("#trade-error").textContent = message;
            else notice.textContent = message;
        } finally {
            delete control.dataset.busy;
            button.disabled = false;
        }
    };
}

function tool(label, handler) {
    return action(label, runMarket(handler));
}

function tradeActions(ad) {
    const bar = document.querySelector("#trade");
    bar.replaceChildren(tool("Профиль продавца", () => sellerPage(ad.seller_id)));
    if (!user) {
        bar.append(tool("Войти для покупки", () => { details.close(); openLogin(); }));
        bar.lastElementChild.className = "primary";
    }
    else if (ad.seller_id !== user.user_id && ad.status === "active") {
        bar.append(tool("Написать", async () => {
            const chat = await marketRequest("ads/" + ad.ad_id + "/chat", "POST");
            await thread(chat.chat_id, ad.title);
        }), tool("Купить", () => showPanel("Подтвердить покупку",
            node("h3", ad.title), node("p", "После отправки заявки товар будет зарезервирован за вами."),
            tool("Отправить заявку · " + money(ad.price), async () => {
                await marketRequest("ads/" + ad.ad_id + "/deals", "POST");
                await load(page);
                await orders();
            }))));
    }
    if (user && bar.children.length === 3) bar.lastElementChild.className = "primary buy";
    const error = node("p", "");
    error.id = "trade-error";
    error.setAttribute("role","alert");
    bar.append(error);
}

function money(value) {
    return Number(value).toLocaleString("ru-RU") + " ₽";
}

async function sellerPage(id) {
    const [person, reviews] = await Promise.all([
        marketRequest("users/" + id + "/public"), marketRequest("users/" + id + "/reviews")
    ]);
    const block = node("div", "", "stack");
    if (person.avatar_url) block.append(photo(person.avatar_url, person.display_name, "portrait"));
    if (person.city) block.append(node("span", person.city));
    block.append(node("b", person.review_count ? "★ " + person.rating.toFixed(1) + " · Отзывов: " + person.review_count : "Пока без оценок"),
        node("h3", "Активные объявления · " + person.ads.length));
    for (const ad of person.ads) block.append(tool(ad.title + " · " + money(ad.price), () => {
        panel.close();
        setCatalogMode(false);
        load(1);
        return showDetails(ad.ad_id, document.querySelector("#page-title"));
    }));
    if (reviews.length) block.append(node("h3", "Отзывы"));
    for (const r of reviews) block.append(node("p", "★ " + r.rating + "  " + (r.comment || "Без комментария"), "tile"));
    showPanel(person.display_name, block);
}

async function inbox() {
    const chats = await marketRequest("chats");
    const rows = chats.map(c => tool(c.partner + " · " + c.title + (c.unread ? " · Новых: " + c.unread : ""),
        () => thread(c.chat_id, c.title)));
    showPanel("Сообщения", ...rows.length ? rows : [node("p", "Откройте объявление и нажмите «Написать».")]);
}
document.querySelector("#inbox").onclick = runMarket(inbox);

async function thread(id, title) {
    const path = "chats/" + id;
    const log = node("div", "", "messages");
    log.setAttribute("role", "log");
    const composer = node("form", "", "stack");
    const input = node("textarea", "");
    input.placeholder = "Ваше сообщение";
    input.maxLength = 2000;
    input.required = true;
    const send = node("button", "Отправить");
    send.type = "submit";
    composer.append(input, send);
    let previous = "";
    let pending = false;
    async function refresh() {
        if (pending) return;
        pending = true;
        try {
            const messages = await marketRequest(path + "/messages");
            if (!log.isConnected || !panel.open) return;
            const key = JSON.stringify(messages);
            if (previous !== key) {
                log.replaceChildren();
                for (const m of messages) {
                    const mine = m.sender_id === user.user_id;
                    const line = node("div", m.text, mine ? "bubble own" : "bubble");
                    line.append(node("small", new Date(m.sent_at).toLocaleString("ru-RU") +
                        (mine && m.read_at ? " · Прочитано" : "")));
                    log.append(line);
                }
                log.scrollTop = log.scrollHeight;
                previous = key;
            }
            if (messages.some(m => m.sender_id !== user.user_id && !m.read_at) && !document.hidden)
                await marketRequest(path + "/read", "PATCH");
        } finally { pending = false; }
    }
    composer.onsubmit = runMarket(async () => {
        if (!input.value.trim()) throw new Error("Введите текст сообщения");
        await marketRequest(path + "/messages", "POST", {text: input.value.trim()});
        input.value = "";
        await refresh();
        input.focus();
    });
    showPanel(title, tool("Все сообщения", inbox), log, composer);
    await refresh();
    const timer = setInterval(() => {
        if (!panel.open || !log.isConnected) clearInterval(timer);
        else if (!document.hidden) refresh().catch(() => clearInterval(timer));
    }, 3000);
}

async function orders() {
    const items = await marketRequest("deals");
    const labels = {pending:"Ожидает продавца", accepted:"Заявка принята", completed:"Завершена", cancelled:"Отменена"};
    const rows = [];
    for (const d of items) {
        const sell = d.seller_id === user.user_id;
        const box = node("div", "", "tile stack");
        const path = "deals/" + d.deal_id + "/";
        box.append(node("small", (sell ? "Продажа" : "Покупка") + " · " + labels[d.status]),
            node("b", d.title + " · " + money(d.deal_price)),
            tool(d.partner, () => sellerPage(d.partner_id)));
        const change = async verb => {
            await marketRequest(path + verb, "PATCH");
            await load(page);
            await orders();
        };
        if (sell && d.status === "pending") box.append(tool("Принять заявку", () => change("accept")));
        if (d.status === "accepted") {
            if (sell ? d.seller_confirmed_at : d.buyer_confirmed_at)
                box.append(node("p", "Вы подтвердили сделку. Ждём второго участника."));
            else box.append(tool("Подтвердить завершение", () => showPanel("Завершение сделки",
                node("p", sell ? "Вы передали товар и получили оплату?" : "Вы получили товар и оплатили его?"),
                tool("Да, подтверждаю", () => change("confirm")), tool("Назад", orders))));
        }
        if (["pending","accepted"].includes(d.status))
            box.append(tool("Отменить сделку", () => showPanel("Отменить сделку?", node("p", d.title),
                tool("Да, отменить", () => change("cancel")), tool("Назад", orders))));
        if (d.status === "completed")
            box.append(d.reviewed ? node("small", "Отзыв отправлен") : tool("Оставить отзыв", () => reviewForm(d, path)));
        rows.push(box);
    }
    showPanel("Сделки", ...rows.length ? rows : [node("p", "Здесь появятся ваши покупки и продажи.")], tool("Обновить", orders));
}
document.querySelector("#orders").onclick = runMarket(orders);

function reviewForm(d, path) {
    const form = node("form", "", "stack");
    const rating = node("select", "");
    rating.setAttribute("aria-label", "Оценка");
    rating.add(new Option("Выберите оценку", ""));
    rating.required = true;
    for (let i = 5; i >= 1; i--) rating.add(new Option("★".repeat(i), i));
    const comment = node("textarea", "");
    comment.placeholder = "Комментарий (необязательно)";
    const submit = node("button", "Отправить отзыв");
    submit.type = "submit";
    form.append(rating, comment, submit);
    form.onsubmit = runMarket(async () => {
        await marketRequest(path + "reviews", "POST", {rating:Number(rating.value), comment:comment.value.trim() || null});
        await orders();
    });
    showPanel("Отзыв · " + d.partner, node("p", d.title), form, tool("Назад", orders));
}
