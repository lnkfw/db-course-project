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

async function marketRequest(path, method = "GET", data, paged = false) {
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
    if (paged) return {items: value, total: Number(r.headers.get("X-Total-Count"))};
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

function pagedList(path, filter, render, empty, size = 3, chat = false) {
    const root = node("section", "", "stack paged");
    const controls = node("div", "", "list-controls");
    const sort = node("select", "");
    sort.setAttribute("aria-label", "Порядок записей");
    sort.add(new Option("Сначала новые", "newest"));
    sort.add(new Option("Сначала старые", "oldest"));
    const field = node(chat ? "input" : "select", "");
    field.setAttribute("aria-label", filter.label);
    if (chat) {
        sort.options[0].text = "С конца чата";
        sort.options[1].text = "С начала чата";
        field.type = "search";
        field.placeholder = "Поиск в чате";
        field.maxLength = 200;
    } else {
        for (const [value, label] of filter.options) field.add(new Option(label, value));
    }
    controls.append(field, sort);
    const list = node("div", "", chat ? "messages" : "stack list-items");
    if (chat) list.setAttribute("role", "log");
    const footer = node("div", "", "list-pages");
    const count = node("span", "");
    count.setAttribute("aria-live", "polite");
    const prev = action("← Назад", () => refresh(current - 1));
    const next = action("Далее →", () => refresh(current + 1));
    footer.append(prev, count, next);
    const error = node("div", "", "list-error");
    error.setAttribute("role", "alert");
    root.append(controls, list, footer, error);
    let current = 1;
    let version = 0;
    let busy = false;
    let last = "";
    let delay;

    async function refresh(target = current, poll = false) {
        clearTimeout(delay);
        const request = ++version;
        busy = true;
        const params = new URLSearchParams({page: target, limit: size, sort: sort.value});
        if (field.value.trim()) params.set(filter.key, field.value.trim());
        try {
            const {items, total} = await marketRequest(path + "?" + params, "GET", undefined, true);
            if (request !== version || !root.closest("dialog[open]")) return;
            const pages = Math.max(1, Math.ceil(total / size));
            if (target > pages) return await refresh(pages);
            current = target;
            error.replaceChildren();
            count.textContent = pages > 1 ? target + " из " + pages + " · Всего " + total : "Всего " + total;
            prev.hidden = next.hidden = pages === 1;
            prev.disabled = current === 1;
            next.disabled = current === pages;
            const key = JSON.stringify(items);
            if (!poll || key !== last) {
                const atBottom = list.scrollHeight - list.clientHeight - list.scrollTop < 32;
                const offset = list.scrollTop;
                const rows = chat && sort.value === "newest" ? [...items].reverse() : items;
                list.replaceChildren(...rows.map(render));
                if (!items.length) list.append(node("p", field.value ? "Ничего не найдено" : empty));
                list.scrollTop = chat && sort.value === "newest" && (!poll || atBottom)
                    ? list.scrollHeight : poll ? offset : 0;
                last = key;
            }
            if (chat && !document.hidden) {
                const ids = new URLSearchParams();
                for (const m of items) {
                    if (m.sender_id !== user.user_id && !m.read_at) ids.append("message_ids", m.message_id);
                }
                if (ids.size) await marketRequest(path.replace(/messages$/, "read?") + ids, "PATCH");
            }
        } catch (e) {
            if (version === request) error.replaceChildren("Не удалось загрузить данные. ",
                action("Повторить", () => refresh(target)));
        } finally {
            if (version === request) busy = false;
        }
    }
    sort.onchange = () => refresh(1);
    if (chat) {
        field.oninput = () => {
            version++;
            busy = true;
            clearTimeout(delay);
            delay = setTimeout(() => refresh(1), 250);
        };
    } else field.onchange = () => refresh(1);

    return {root, refresh, poll() {
        if (!busy && current === 1 && !document.hidden) refresh(1, true);
    }, latest() {
        field.value = "";
        sort.value = "newest";
        return refresh(1);
    }};
}

function reviewPages(id) {
    return pagedList("users/" + id + "/reviews", {
        key: "rating", label: "Оценка",
        options: [["", "Все оценки"], ...[5,4,3,2,1].map(n => [n, "★".repeat(n)])]
    }, review => {
        const item = node("div", "", "tile review-card");
        const date = new Date(review.created_at).toLocaleDateString("ru-RU", {dateStyle: "medium"});
        item.append(node("b", "★".repeat(review.rating) + "☆".repeat(5 - review.rating)),
            node("small", date), node("p", review.comment || "Без комментария"));
        return item;
    }, "Пока нет отзывов");
}

async function sellerPage(id) {
    const person = await marketRequest("users/" + id + "/public");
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
    const reviews = reviewPages(id);
    if (person.review_count) block.append(node("h3", "Отзывы"), reviews.root);
    showPanel(person.display_name, block);
    if (person.review_count) await reviews.refresh();
}

async function inbox() {
    const chats = pagedList("chats", {
        key: "unread_only", label: "Показать чаты",
        options: [["", "Все чаты"], ["true", "Непрочитанные"]]
    }, c => tool(c.partner + " · " + c.title + (c.unread ? " · Новых: " + c.unread : ""),
        () => thread(c.chat_id, c.title)), "Откройте объявление и нажмите «Написать».");
    showPanel("Сообщения", chats.root);
    await chats.refresh();
}
document.querySelector("#inbox").onclick = runMarket(inbox);

async function thread(id, title) {
    const path = "chats/" + id + "/messages";
    const history = pagedList(path, {key: "q", label: "Поиск в чате"}, m => {
        const mine = m.sender_id === user.user_id;
        const line = node("div", m.text, mine ? "bubble own" : "bubble");
        line.append(node("small", new Date(m.sent_at).toLocaleString("ru-RU") +
            (mine && m.read_at ? " · Прочитано" : "")));
        return line;
    }, "Начните переписку", 10, true);
    const composer = node("form", "", "stack");
    const input = node("textarea", "");
    input.placeholder = "Ваше сообщение";
    input.maxLength = 2000;
    input.required = true;
    const send = node("button", "Отправить");
    send.type = "submit";
    composer.append(input, send);
    composer.onsubmit = runMarket(async () => {
        if (!input.value.trim()) throw new Error("Введите текст сообщения");
        await marketRequest(path, "POST", {text: input.value.trim()});
        input.value = "";
        await history.latest();
        input.focus();
    });
    showPanel(title, tool("Все сообщения", inbox), history.root, composer);
    await history.refresh();
    const timer = setInterval(() => {
        if (!panel.open || !history.root.isConnected) clearInterval(timer);
        else history.poll();
    }, 3000);
}

async function orders() {
    const labels = {pending:"Ожидает продавца", accepted:"Заявка принята", completed:"Завершена", cancelled:"Отменена"};
    const deals = pagedList("deals", {
        key: "status", label: "Статус сделки",
        options: [["", "Все сделки"], ...Object.entries(labels)]
    }, d => {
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
        return box;
    }, "Здесь появятся ваши покупки и продажи.");
    showPanel("Сделки", deals.root, tool("Обновить", () => deals.refresh()));
    await deals.refresh();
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
