const api = "/api/v1/ads";
const search = document.querySelector("#search");
const form = document.querySelector("#create");
const dialog = form.closest("dialog");
const result = document.querySelector("#result");
const list = document.querySelector("section");
const error = form.querySelector("[role=alert]");
const categorySelect = form.elements.category_id;
const notice = document.querySelector("#notice");
const categories = new Map();
const publish = document.querySelector("#publish");
const account = document.querySelector("#account");
const auth = document.querySelector("#auth");
const sign = document.querySelector("#sign");
const profile = document.querySelector("#profile");
const registerButton = document.querySelector("#register");
const categoryPanel = document.querySelector("#category-panel");
const categoryMenu = categoryPanel.querySelector("details");
const compactMenu = matchMedia("(max-width: 760px)");
categoryMenu.open = !compactMenu.matches;
compactMenu.onchange = () => { categoryMenu.open = !compactMenu.matches; };
const details = document.querySelector("#details");
let user = null;
let registering = false;
let resumePublish = false;

function authHeaders() {
    return {Authorization: "Bearer " + sessionStorage.getItem("token")};
}

const myAdsButton = document.querySelector("#my-ads");
const statusFilters = document.querySelector("#status-filters");
const statusNames = {
    active: "Активно", hidden: "Скрыто", reserved: "В резерве", sold: "Продано"
};
const favoritesButton = document.querySelector("#favorites");
const favoriteApi = "/api/v1/favorites";
let favoritesMode = false;
let favoriteIds = null;
let myAdsMode = false;

favoritesButton.onclick = () => {
    setCatalogMode(false, !favoritesMode);
    load(1);
};

async function toggleFavorite(id, button) {
    const owner = user;
    const saved = favoriteIds.has(id);
    button.disabled = true;
    try {
        const response = await fetch(favoriteApi + "/" + id, {
            method: saved ? "DELETE" : "PUT", headers: authHeaders()
        });
        if (user !== owner) return;
        if (response.status === 401) return expireSession();
        if (!response.ok) throw new Error();
        notice.textContent = "";
        await load(page);
    } catch {
        if (user === owner) notice.textContent = "Не удалось обновить избранное. Попробуйте ещё раз.";
    } finally {
        button.disabled = false;
    }
}
let selectedStatus = "";

function selectStatus(value) {
    selectedStatus = value;
    for (const button of statusFilters.children) {
        button.setAttribute("aria-pressed", String(button.dataset.status === value));
    }
}

function setCatalogMode(mine, saved = false) {
    favoritesMode = saved;
    favoritesButton.textContent = saved ? "Вернуться в каталог" : "♡ Избранное";
    myAdsMode = mine;
    selectStatus("");
    document.querySelector("#page-title").textContent = saved ? "Избранное" : mine ? "Мои объявления" : "Объявления";
    myAdsButton.textContent = mine ? "Вернуться в каталог" : "Мои объявления";
    categoryPanel.hidden = search.hidden = mine || saved;
    statusFilters.hidden = !mine;
    notice.textContent = "";
}

myAdsButton.onclick = () => {
    setCatalogMode(!myAdsMode);
    load(1);
};
statusFilters.onclick = event => {
    const button = event.target.closest("button");
    if (!button) return;
    selectStatus(button.dataset.status);
    load(1);
};

function clearSession() {
    setCatalogMode(false);
    document.querySelector("#orders").hidden = document.querySelector("#inbox").hidden = true;
    myAdsButton.hidden = true;
    favoritesButton.hidden = true;
    favoriteIds = null;
    list.replaceChildren();
    nav.hidden = true;
    sessionStorage.removeItem("token");
    user = null;
    account.textContent = "Войти";
    profileForm.reset();
    avatar.replaceChildren();
    registerButton.hidden = false;
}

async function loadUser() {
    if (!sessionStorage.getItem("token")) return;
    const response = await fetch("/api/v1/users/me", {headers: authHeaders()});
    if (response.status === 401) return clearSession();
    if (!response.ok) throw new Error();
    user = await response.json();
    registerButton.hidden = true;
    document.querySelector("#orders").hidden = document.querySelector("#inbox").hidden = false;
    myAdsButton.hidden = false;
    account.textContent = user.display_name;
    renderAccount();
}

function chooseMode(register) {
    registering = register;
    const title = register ? "Регистрация" : "Вход";
    auth.querySelector("h2").textContent = title;
    sign.querySelector("[type=submit]").textContent = register ? "Зарегистрироваться" : "Войти";
    sign.querySelector("#switch").textContent = register ? "Уже есть аккаунт" : "Создать аккаунт";
    sign.querySelector("[role=alert]").textContent = "";
    sign.querySelector("#name-field").hidden = !register;
    sign.elements.display_name.disabled = !register;
    sign.elements.password.minLength = register ? 8 : 1;
    sign.elements.password.placeholder = register ? "Минимум 8 символов" : "";
    sign.elements.password.autocomplete = register ? "new-password" : "current-password";
}

function openLogin(resume = false, register = false) {
    resumePublish = resume;
    sign.reset();
    chooseMode(register);
    auth.showModal();
}

registerButton.onclick = () => openLogin(false, true);
account.onclick = () => user ? openProfile() : openLogin();
document.querySelectorAll(".dismiss").forEach(button => {
    button.onclick = () => button.closest("dialog").close();
});
document.querySelector("#switch").onclick = () => chooseMode(!registering);
document.querySelector("#logout").onclick = () => {
    clearSession();
    profile.close();
    load(page);
};

sign.onsubmit = async event => {
    event.preventDefault();
    const payload = Object.fromEntries(new FormData(sign));
    const feedback = sign.querySelector("[role=alert]");
    feedback.textContent = "";
    if (registering && !payload.display_name.trim()) {
        feedback.textContent = "Укажите имя.";
        return;
    }
    sign.querySelectorAll("button").forEach(button => button.disabled = true);
    try {
        const response = await fetch("/api/v1/auth/" + (registering ? "register" : "login"), {
            method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(payload)
        });
        const body = await response.json();
        if (!response.ok) {
            feedback.textContent = typeof body.detail === "string" ? body.detail : "Проверьте имя, почту и пароль.";
            return;
        }
        sessionStorage.setItem("token", body.access_token);
        await loadUser();
        sign.reset();
        auth.close();
        await load(page);
        if (user && resumePublish && !dialog.open) openForm();
    } catch {
        feedback.textContent = "Не удалось войти. Проверьте соединение.";
    } finally {
        sign.querySelectorAll("button").forEach(button => button.disabled = false);
    }
};
auth.oncancel = event => {
    if (sign.querySelector("[type=submit]").disabled) event.preventDefault();
};

async function refreshCategories() {
    const response = await fetch("/api/v1/categories");
    if (!response.ok) throw new Error();
    for (const {category_id, name} of await response.json()) {
        categories.set(category_id, name);
        categorySelect.add(new Option(name, category_id));

    }
    renderCategories();
    publish.disabled = categories.size === 0;
}

function renderCategories() {
    const group = document.querySelector("#category-list");
    const field = search.elements.category_id;
    group.replaceChildren();
    for (const [id, name] of [["", "Все категории"], ...categories]) {
        const button = action(name, () => {
            field.value = String(id);
            for (const option of group.children) {
                option.setAttribute("aria-pressed", String(option === button));
            }
            document.querySelector("#chosen-category").textContent = id ? name : "";
            if (compactMenu.matches) {
                categoryMenu.open = false;
                categoryMenu.querySelector("summary").focus();
            }
            load(1, true);
        });
        button.setAttribute("aria-pressed", String(field.value === String(id)));
        group.append(button);
    }
}

async function showDetails(id, button) {
    button.disabled = true;
    notice.textContent = "";
    try {
        const url = api + (myAdsMode ? "/my/" : "/") + id;
        const response = await fetch(url, {headers: myAdsMode ? authHeaders() : {}});
        if (response.status === 401) return expireSession();
        if (response.status === 404) {
            notice.textContent = "Объявление больше недоступно.";
            await load(page);
            return;
        }
        if (!response.ok) throw new Error();
        const ad = await response.json();
        if (!button.isConnected || document.querySelector("dialog[open]")) return;
        details.querySelector("small").textContent = categories.get(ad.category_id) || "Категория недоступна";
        details.querySelector("h2").textContent = ad.title;
        details.querySelector("b").textContent = Number(ad.price).toLocaleString("ru-RU") + " ₽";
        details.querySelector("p").textContent = ad.description;
        const date = new Date(ad.created_at).toLocaleDateString("ru-RU", {dateStyle:"long"});
        details.querySelector("time").textContent = "Опубликовано " + date;
        tradeActions(ad);
        renderGallery(ad);
        details.showModal();
    } catch {
        notice.textContent = "Не удалось загрузить объявление. Попробуйте ещё раз.";
    } finally {
        button.disabled = false;
    }
}

function expireSession() {
    clearSession();
    load(1, true);
    openLogin();
}

async function changeVisibility(ad, button) {
    button.disabled = true;
    const status = ad.status === "active" ? "hidden" : "active";
    try {
        const response = await fetch(api + "/" + ad.ad_id + "/visibility", {
            method: "PATCH",
            headers: {"Content-Type": "application/json", ...authHeaders()},
            body: JSON.stringify({status})
        });
        if (response.status === 401) return expireSession();
        const body = await response.json();
        if (!response.ok) {
            notice.textContent = typeof body.detail === "string" ? body.detail : "Не удалось изменить статус.";
            return;
        }
        notice.textContent = status === "hidden"
            ? "Объявление скрыто. Оно доступно в разделе «Мои объявления»."
            : "Объявление снова в каталоге.";
        await load(page);
    } catch {
        notice.textContent = "Не удалось связаться с сервером.";
    } finally {
        button.disabled = false;
    }
}

function card(ad) {
    const item = document.querySelector("#ad-card").content.firstElementChild.cloneNode(true);
    const edit = item.querySelector(".edit-ad");
    const price = Number(ad.price).toLocaleString("ru-RU") + " ₽";
    for (const [tag, value] of [["small", categories.get(ad.category_id) ?? "Категория недоступна"], ["h2", ad.title],
                                ["b", price], ["p", ad.description]]) {
        const field = document.createElement(tag);
        field.textContent = value;
        edit.before(field);
    }
    if (ad.updated_at && ad.updated_at !== ad.created_at) {
        const time = document.createElement("small");
        time.textContent = "Изменено " + new Date(ad.updated_at).toLocaleString("ru-RU");
        edit.before(time);
    }
    const owner = ad.seller_id === user?.user_id;
    if (owner) {
        const badge = document.createElement("div");
        badge.className = "ad-status status-" + ad.status;
        badge.textContent = statusNames[ad.status];
        item.prepend(badge);
    }
    if (owner && ["active", "hidden"].includes(ad.status)) {
        edit.onclick = () => openForm(ad);
        const toggle = document.createElement("button");
        toggle.type = "button";
        toggle.className = "visibility-button";
        toggle.textContent = ad.status === "active" ? "Скрыть объявление" : "Опубликовать снова";
        toggle.onclick = () => changeVisibility(ad, toggle);
        edit.after(toggle);
    } else {
        edit.remove();
    }
    if (user && !owner && favoriteIds) {
        const saved = favoriteIds.has(ad.ad_id);
        const button = action(saved ? "♥ В избранном" : "♡ В избранное",
            () => toggleFavorite(ad.ad_id, button));
        button.setAttribute("aria-pressed", String(saved));
        button.title = saved ? "Убрать из избранного" : "Добавить в избранное";
        item.append(button);
    }
    const more = item.querySelector(".more");
    if (ad.image_urls?.length) item.prepend(photo(ad.image_urls[0], ad.title, "cover"));
    more.onclick = () => showDetails(ad.ad_id, more);
    return item;
}

let request;
const nav = document.querySelector("nav");
const limit = 3;
let page = 1;
let applied = new URLSearchParams();
document.querySelector("#prev").onclick = () => load(page - 1);
document.querySelector("#next").onclick = () => load(page + 1);
search.elements.sort.onchange = () => load(1, true);

async function load(target = 1, fresh = false) {
    nav.hidden = true;
    request?.abort();
    request = new AbortController();
    if (fresh || !applied.size) applied = new URLSearchParams(new FormData(search));
    const params = new URLSearchParams(myAdsMode || favoritesMode ? "" : applied);
    if (myAdsMode && selectedStatus) params.set("status", selectedStatus);
    params.set("page", target);
    params.set("limit", limit);
    if (!params.get("category_id")) params.delete("category_id");
    result.textContent = "Загрузка…";
    list.replaceChildren();
    try {
        const {signal} = request;
        if (user && !myAdsMode) {
            const ids = await fetch(favoriteApi + "/ids", {signal, headers: authHeaders()});
            if (ids.status === 401) return expireSession();
            const values = ids.ok ? await ids.json() : null;
            if (signal.aborted) return;
            favoriteIds = values ? new Set(values) : null;
            favoritesButton.hidden = !favoriteIds && !favoritesMode;
            if (!favoriteIds && favoritesMode) throw new Error();
        }
        const url = favoritesMode ? favoriteApi : myAdsMode ? api + "/my" : api;
        const response = await fetch(url + "?" + params, {
            signal, headers: myAdsMode || favoritesMode ? authHeaders() : {}
        });
        if (response.status === 401 && (myAdsMode || favoritesMode)) return expireSession();
        if (!response.ok) throw new Error();
        const ads = await response.json();
        if (!ads.length && target > 1) return load(target - 1);
        list.replaceChildren(...ads.map(card));
        const total = Number(response.headers.get("X-Total-Count"));
        page = target;
        nav.hidden = total <= limit;
        document.querySelector("#prev").disabled = page === 1;
        document.querySelector("#next").disabled = page * limit >= total;
        document.querySelector("#page").textContent = page + " из " + Math.ceil(total / limit);
        if (total) result.textContent = "Найдено объявлений: " + total;
        else if (favoritesMode) result.textContent = "В избранном пока нет доступных объявлений.";
        else if (myAdsMode) result.textContent = selectedStatus
            ? "Нет объявлений с таким статусом." : "У вас пока нет объявлений.";
        else result.textContent = params.get("q") || params.get("category_id")
            ? "По вашему запросу ничего не найдено."
            : "Объявлений пока нет. Разместите первое.";
    } catch (e) {
        if (e.name !== "AbortError") result.textContent = favoritesMode ? "Не удалось загрузить избранное." : "Не удалось загрузить объявления. Нажмите «Найти» ещё раз.";
    }
}

search.onsubmit = event => {
    event.preventDefault();
    load(1, true);
};
let editing = null;
const submit = form.querySelector("[type=submit]");
const cancel = form.querySelector("footer [type=button]");

function openForm(ad = null) {
    editing = ad;
    form.reset();
    photos = [...(ad?.image_urls || [])];
    renderPhotos();
    error.textContent = "";
    notice.textContent = "";
    document.querySelector("#heading").textContent = ad ? "Редактирование объявления" : "Новое объявление";
    submit.textContent = ad ? "Сохранить изменения" : "Опубликовать";

    if (ad) {
        for (const key of ["title", "description", "price", "category_id"]) {
            form.elements[key].value = ad[key];
        }
    }
    dialog.showModal();
}

publish.onclick = () => user ? openForm() : openLogin(true);
cancel.onclick = () => dialog.close();
dialog.oncancel = event => {
    if (submit.disabled) event.preventDefault();
};

form.onsubmit = async event => {
    event.preventDefault();
    const data = Object.fromEntries(new FormData(form));
    data.category_id = Number(data.category_id);
    data.image_urls = photos;
    if (editing) {
        for (const key of Object.keys(data)) {
            if (key === "image_urls" ? JSON.stringify(photos) === JSON.stringify(editing.image_urls) : String(data[key]) === String(editing[key])) delete data[key];
        }
        if (!Object.keys(data).length) {
            error.textContent = "Измените хотя бы одно поле.";
            return;
        }
    }
    submit.disabled = cancel.disabled = true;
    error.textContent = "";
    try {
        if (data.image_urls) {
            data.image_urls = [];
            for (const photoUrl of photos) data.image_urls.push(await upload(photoUrl));
        }
        const response = await fetch(editing ? api + "/" + editing.ad_id : api, {
            method: editing ? "PATCH" : "POST",
            headers: {"Content-Type": "application/json", ...authHeaders()},
            body: JSON.stringify(data)
        });
        if (!response.ok) {
            if (response.status === 401) {
                dialog.close();
                expireSession();
                return;
            }
            if (response.status === 405) {
                error.textContent = "Этот сервер не поддерживает редактирование. Проверьте порт в терминале Uvicorn.";
                return;
            }
            const body = await response.json();
            error.textContent = typeof body.detail === "string" ? body.detail : "Проверьте название, описание, категорию и цену.";
            return;
        }
        const saved = await response.json();
        notice.textContent = (editing ? "Изменения сохранены. " : "Объявление опубликовано. ") +
            saved.title + " · " + Number(saved.price).toLocaleString("ru-RU") + " ₽";
        if (!editing) {
            selectStatus("");
            search.reset();
            search.elements.category_id.value = "";
        }
        await load(editing ? page : 1, !editing);
        dialog.close();
    } catch (err) {
        error.textContent = err instanceof UploadError ? err.message : "Не удалось получить ответ сервера.";
    } finally {
        submit.disabled = cancel.disabled = false;
    }
};

async function startCatalog() {
    try {
        await refreshCategories();
    } catch {
        notice.textContent = "Не удалось загрузить категории. Обновите страницу.";
    }
    try {
        await loadUser();
    } catch {
        notice.textContent = "Не удалось загрузить профиль. Обновите страницу.";
    }
    await load();
}
const profileForm = document.querySelector("#profile-form");
const avatar = document.querySelector("#avatar");
const photoFiles = document.querySelector("#photo-files");
const avatarFile = document.querySelector("#avatar-file");
let avatarUrl = null;
const selectedFiles = new Map();
class UploadError extends Error {}

function release(url) {
    if (selectedFiles.delete(url)) URL.revokeObjectURL(url);
}
function localPhoto(file) {
    if (!["image/jpeg","image/png","image/webp"].includes(file.type))
        throw new UploadError("Выберите JPEG, PNG или WebP.");
    if (file.size > 8 * 1024 * 1024) throw new UploadError("Максимальный размер фото — 8 МБ.");
    const url = URL.createObjectURL(file);
    selectedFiles.set(url, {file});
    return url;
}
async function upload(url) {
    const entry = selectedFiles.get(url);
    if (!entry) return url;
    if (entry.saved) return entry.saved;
    const data = new FormData();
    data.append("file", entry.file);
    const response = await fetch("/api/v1/images", {
        method: "POST", headers: authHeaders(), body: data
    });
    const result = await response.json();
    if (!response.ok) throw new UploadError(typeof result.detail === "string" ? result.detail : "Не удалось загрузить фото.");
    entry.saved = result.url;
    return entry.saved;
}
dialog.onclose = () => {
    photos.forEach(release);
    photos = [];
    renderPhotos();
};
profile.onclose = () => release(avatarUrl);
let photos = [];

function photo(url, alt, className) {
    const image = document.createElement("img");
    image.className = className;
    image.alt = alt;
    image.referrerPolicy = "no-referrer";
    image.onerror = () => {
        const fallback = document.createElement("span");
        fallback.className = className + " missing";
        fallback.textContent = className === "avatar" ? alt.slice(0,1) : "Фото недоступно";
        image.replaceWith(fallback);
    };
    image.src = url;
    return image;
}

function renderAccount() {
    account.textContent = user.display_name;
    if (user.avatar_url) account.prepend(photo(user.avatar_url, "", "avatar"));
}

function openProfile() {
    profileForm.querySelector("[role=alert]").textContent = "";
    for (const field of profileForm.querySelectorAll("input")) field.value = user[field.name] ?? "";
    avatarUrl = user.avatar_url;
    previewAvatar();
    selectProfilePart(false);
    loadMyReviews(user.user_id);
    profile.showModal();
    profile.scrollTop = 0;
}

function previewAvatar() {
    avatar.replaceChildren();
    if (avatarUrl) avatar.append(photo(avatarUrl, user.display_name, "avatar"));
    document.querySelector("#remove-avatar").hidden = !avatarUrl;
}
avatarFile.onchange = () => {
    if (!avatarFile.files.length) return;
    const feedback = profileForm.querySelector("[role=alert]");
    try {
        const url = localPhoto(avatarFile.files[0]);
        release(avatarUrl);
        avatarUrl = url;
        feedback.textContent = "";
        previewAvatar();
    } catch (err) { feedback.textContent = err.message; }
    avatarFile.value = "";
};
document.querySelector("#remove-avatar").onclick = () => {
    release(avatarUrl);
    avatarUrl = null;
    previewAvatar();
};

profileForm.onsubmit = async event => {
    event.preventDefault();
    const feedback = profileForm.querySelector("[role=alert]");
    feedback.textContent = "";
    const data = Object.fromEntries(new FormData(profileForm));
    for (const key in data) data[key] = data[key].trim() || null;
    const button = profileForm.querySelector("[type=submit]");
    button.disabled = true;
    const session = sessionStorage.getItem("token");
    try {
        data.avatar_url = await upload(avatarUrl);
        const response = await fetch("/api/v1/users/me", {
            method:"PATCH", headers:{"Content-Type":"application/json", ...authHeaders()},
            body:JSON.stringify(data)
        });
        const body = await response.json();
        if (session !== sessionStorage.getItem("token")) return;
        if (response.status === 401) {
            profile.close();
            return expireSession();
        }
        if (!response.ok) {
            feedback.textContent = typeof body.detail === "string" ? body.detail : "Проверьте данные профиля.";
            return;
        }
        user = body;
        renderAccount();
        profile.close();
        notice.textContent = "Профиль сохранён";
    } catch (err) {
        feedback.textContent = err instanceof UploadError ? err.message : "Не удалось сохранить профиль.";
    } finally {
        button.disabled = false;
    }
};

function action(label, handler) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.onclick = handler;
    return button;
}

function renderPhotos() {
    const container = document.querySelector("#photos");
    container.replaceChildren();
    photos.forEach((url, index) => {
        const row = document.createElement("div");
        row.className = "row photo-row";
        row.append(photo(url, "Фото " + (index + 1), "thumb"));
        if (!index) row.append("Обложка");
        else row.append(action("На обложку", () => {
            photos.unshift(...photos.splice(index, 1));
            renderPhotos();
        }));
        if (index > 1) row.append(action("Выше", () => {
            [photos[index-1], photos[index]] = [photos[index], photos[index-1]];
            renderPhotos();
        }));
        row.append(action("Убрать", () => {
            release(photos[index]);
            photos.splice(index, 1);
            renderPhotos();
        }));
        container.append(row);
    });
}

photoFiles.onchange = () => {
    error.textContent = "";
    for (const file of photoFiles.files) {
        if (photos.length >= 10) {
            error.textContent = "Можно добавить до 10 фотографий.";
            break;
        }
        try { photos.push(localPhoto(file)); }
        catch (err) { error.textContent = err.message; break; }
    }
    photoFiles.value = "";
    renderPhotos();
};

function renderGallery(ad) {
    const gallery = document.querySelector("#gallery");
    gallery.replaceChildren();
    const urls = ad.image_urls || [];
    if (!urls.length) return;
    let index = 0;
    const display = () => {
        gallery.replaceChildren(photo(urls[index], ad.title, "large-photo"));
        if (urls.length < 2) return;
        const controls = document.createElement("div");
        controls.className = "row";
        const step = n => {
            index = (index + n + urls.length) % urls.length;
            display();
        };
        controls.append(action("Назад", () => step(-1)), (index+1) + " из " + urls.length,
                        action("Далее", () => step(1)));
        gallery.append(controls);
    };
    display();
}
startCatalog();


const myRating = document.querySelector("#my-rating");
const reviewList = document.querySelector("#review-list");
const reviewPanel = document.querySelector("#my-reviews");
const [dataButton, reviewsButton] = document.querySelectorAll("#profile-switch button");

function selectProfilePart(showReviews) {
    profileForm.hidden = showReviews;
    reviewPanel.hidden = !showReviews;
    dataButton.setAttribute("aria-pressed", String(!showReviews));
    reviewsButton.setAttribute("aria-pressed", String(showReviews));
}

dataButton.onclick = () => selectProfilePart(false);
reviewsButton.onclick = () => selectProfilePart(true);

let reviewRequest;
profile.addEventListener("close", () => reviewRequest?.abort());

async function loadMyReviews(id) {
    reviewRequest?.abort();
    reviewRequest = new AbortController();
    const {signal} = reviewRequest;
    myRating.textContent = "Загружаем оценки…";
    reviewList.replaceChildren();
    try {
        const response = await fetch("/api/v1/users/" + id + "/reviews", {signal});
        if (!response.ok) throw new Error();
        const reviews = await response.json();
        if (signal.aborted) return;
        if (!reviews.length) {
            myRating.textContent = "Пока нет оценок";
            reviewList.textContent = "Здесь появятся отзывы, которые оставят о вас после завершения сделок.";
            return;
        }
        const average = reviews.reduce((sum, item) => sum + item.rating, 0) / reviews.length;
        myRating.textContent = "★ " + average.toLocaleString("ru-RU", {
            minimumFractionDigits: 1, maximumFractionDigits: 1
        }) + " из 5 · Отзывов: " + reviews.length;
        reviews.sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at));
        for (const review of reviews) {
            const item = document.createElement("div");
            const stars = document.createElement("span");
            stars.textContent = "★".repeat(review.rating) + "☆".repeat(5 - review.rating);
            stars.setAttribute("role", "img");
            stars.setAttribute("aria-label", review.rating + " из 5");
            const date = document.createElement("time");
            date.dateTime = review.created_at;
            date.textContent = new Date(review.created_at).toLocaleDateString("ru-RU", {dateStyle: "medium"});
            const comment = document.createElement("p");
            comment.textContent = review.comment || "Без комментария";
            item.append(stars, date, comment);
            reviewList.append(item);
        }
    } catch {
        if (signal.aborted) return;
        myRating.replaceChildren("Не удалось загрузить оценки. ",
            action("Повторить", () => loadMyReviews(id)));
    }
}
