import { drawCat } from "./cat.js";
import { drawRoom, itemThumb } from "./room.js";
import { startFishGame } from "./game.js";
import { call, insideTelegram } from "./api.js";

const tg = window.Telegram?.WebApp;
const app = document.getElementById("app");
const modalRoot = document.getElementById("modal-root");

let S = null;                 // стан з сервера
let tab = "home";
let wardrobeSlot = "hat";
let roomSlot = "wallpaper";
let busy = false;
let gameRunning = false;
let lastStageKey = "";
let lastPet = 0;

const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const haptic = (type = "light") => {
  const h = tg?.HapticFeedback;
  if (!h) return;
  if (["success", "error", "warning"].includes(type)) h.notificationOccurred(type);
  else h.impactOccurred(type);
};
const pet = () => S.pair.pet;
const isF = () => pet().gender === "f";
const gw = (m, f) => (isF() ? f : m);

function toast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(toast.t);
  toast.t = setTimeout(() => el.classList.remove("show"), 2400);
}

async function act(path, body = {}, { quiet = false } = {}) {
  if (busy) return null;
  busy = true;
  try {
    const r = await call(path, body);
    S = r.state;
    render();
    return r.result;
  } catch (e) {
    haptic("error");
    if (!quiet) toast(e.message);
    return null;
  } finally {
    busy = false;
  }
}

async function refresh() {
  if (gameRunning || busy || document.visibilityState !== "visible") return;
  try {
    S = (await call("state")).state;
    render({ soft: true });
  } catch { /* тихо пробуємо наступного разу */ }
}

// ================================================================ рендер

function render(opts = {}) {
  if (!S) return;
  if (!S.pair) return renderWelcome();
  if (!S.pair.pet.name) return renderSetup();
  renderMain(opts);
}

function renderWelcome() {
  const startParam = tg?.initDataUnsafe?.start_param || "";
  const code = startParam.startsWith("join_") ? startParam.slice(5) : "";
  app.innerHTML = `
    <div class="screen-form">
      <div class="hero-cat">${drawCat({ mood: "ok" })}</div>
      <h1>Мур-дім</h1>
      <p class="lead">Котик, якого ви вирощуєте удвох. Годуйте, грайтеся, вдягайте й облаштовуйте кімнатку разом 💞</p>
      <button class="btn block" data-action="create">Створити дім для котика</button>
      <div class="or">або є запрошення від половинки</div>
      <div class="row">
        <input class="input" id="join-code" maxlength="6" placeholder="КОД" value="${esc(code)}" autocomplete="off">
        <button class="btn ghost" data-action="join">Приєднатися</button>
      </div>
    </div>`;
}

function setupForm({ editing = false } = {}) {
  const p = S.pair.pet;
  const g = p.gender || "m";
  return `
    <div class="field"><label>Як звати котика?</label>
      <input class="input" id="f-name" maxlength="24" placeholder="Наприклад, Мурчик" value="${esc(p.name || "")}"></div>
    <div class="field"><label>Котик чи кицька?</label>
      <div class="seg" id="f-gender">
        <button data-g="m" class="${g === "m" ? "on" : ""}">Котик</button>
        <button data-g="f" class="${g === "f" ? "on" : ""}">Кицька</button>
      </div></div>
    <div class="field"><label>День народження котика</label>
      <input class="input" id="f-bday" type="date" value="${esc(p.birthday || "")}"></div>
    <div class="field"><label>Ви разом з… (необовʼязково)</label>
      <input class="input" id="f-together" type="date" value="${esc(S.pair.together_since || "")}"></div>
    ${editing ? "" : `<div class="field"><label>Як тебе називати?</label>
      <input class="input" id="f-nick" maxlength="24" placeholder="${esc(S.me.first_name)}" value="${esc(S.me.nickname || "")}"></div>`}
    <button class="btn block" data-action="save-setup">${editing ? "Зберегти" : "Готово! Знайомимось 🐾"}</button>`;
}

function renderSetup() {
  app.innerHTML = `
    <div class="screen-form">
      <div class="hero-cat">${drawCat({ mood: "happy" })}</div>
      <h1>Знайомство</h1>
      <p class="lead">Розкажіть про вашого котика</p>
      ${setupForm()}
    </div>`;
}

const NAV = [
  ["home", "Дім", '<path d="M4 11 12 4l8 7v9h-5v-6H9v6H4z"/>'],
  ["play", "Гра", '<path d="M3 12c3-5 9-6 13-3l4-3v12l-4-3c-4 3-10 2-13-3z"/><circle cx="8" cy="11" r="1.2" fill="currentColor"/>'],
  ["wardrobe", "Одяг", '<path d="M8 4h8l4 4-3 3-1-1v10H8V10l-1 1-3-3z"/>'],
  ["room", "Кімната", '<path d="M4 18v-6a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v6M4 18h16M6 10V7a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v3M6 18v2M18 18v2"/>'],
  ["us", "Ми", '<path d="M12 20s-7-4.5-7-10a4 4 0 0 1 7-2.5A4 4 0 0 1 19 10c0 5.5-7 10-7 10z"/>'],
];

function renderMain({ soft = false } = {}) {
  if (!app.querySelector(".main")) {
    app.innerHTML = `
      <div class="main">
        <header class="topbar" id="topbar"></header>
        <section class="stage" id="stage"></section>
        <section class="stats" id="stats"></section>
        <section class="panel" id="panel"></section>
        <nav class="nav">${NAV.map(([id, label, icon]) => `
          <button data-action="tab" data-tab="${id}" class="${tab === id ? "on" : ""}">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${icon}</svg>
            ${label}</button>`).join("")}
        </nav>
      </div>`;
    lastStageKey = "";
  }
  document.querySelectorAll(".nav button").forEach(b => b.classList.toggle("on", b.dataset.tab === tab));
  renderTopbar();
  renderStage();
  renderStats();
  // не перемальовуємо панель під час введення тексту
  if (!(soft && document.activeElement?.tagName === "INPUT")) renderPanel();
}

function renderTopbar() {
  const p = S.pair;
  document.getElementById("topbar").innerHTML = `
    <div class="pet-title">
      <h1>${esc(p.pet.name)}</h1>
      <small>${p.pet.age ? esc(p.pet.age) + " · " : ""}${S.partner ? `${esc(S.me.name)} & ${esc(S.partner.name)}` : "чекає на половинку"}</small>
    </div>
    <div class="coins"><i class="coin"></i>${p.coins}</div>`;
}

function outfitOf(eq) {
  return { hat: eq.hat, glasses: eq.glasses, neck: eq.neck };
}

function renderStage(force = false) {
  const p = S.pair;
  const hour = new Date().getHours();
  const key = JSON.stringify([p.equipped, p.mood, p.sleeping, hour]);
  if (key === lastStageKey && !force) return;
  lastStageKey = key;
  document.getElementById("stage").innerHTML = `
    ${drawRoom(p.equipped, { hour, dim: p.sleeping })}
    <div class="cat" data-action="pet-cat" aria-label="Погладити котика">${drawCat({ mood: p.mood, outfit: outfitOf(p.equipped) })}</div>`;
}

function renderStats() {
  const s = S.pair.stats;
  const item = (k, label) => `
    <div class="stat"><div class="lbl"><span>${label}</span><span>${Math.round(s[k])}</span></div>
      <div class="bar ${k} ${s[k] < 25 ? "low" : ""}"><i style="width:${s[k]}%"></i></div></div>`;
  document.getElementById("stats").innerHTML = item("satiety", "Ситість") + item("happiness", "Настрій") + item("energy", "Енергія");
}

function renderPanel() {
  const el = document.getElementById("panel");
  el.innerHTML = { home: panelHome, play: panelPlay, wardrobe: panelWardrobe, room: panelRoom, us: panelUs }[tab]();
}

function nameOf(id) {
  if (!id) return "";
  if (id === S.me.id) return S.me.name;
  if (S.partner && id === S.partner.id) return S.partner.name;
  return "хтось";
}

function fmtTime(ts) {
  const d = new Date(ts * 1000), now = new Date();
  const hm = d.toLocaleTimeString("uk-UA", { hour: "2-digit", minute: "2-digit" });
  return d.toDateString() === now.toDateString() ? hm : d.toLocaleDateString("uk-UA", { day: "numeric", month: "short" }) + " " + hm;
}

function eventsList(limit) {
  const ev = S.pair.events.slice(0, limit);
  if (!ev.length) return `<p class="muted">Поки тихо…</p>`;
  return `<ul class="events">${ev.map(e => `<li><span>${esc(e.text)}</span><time>${fmtTime(e.ts)}</time></li>`).join("")}</ul>`;
}

function panelHome() {
  const p = S.pair, m = p.meals;
  const slotFed = m[m.current];
  const mealName = m.current === "morning" ? "Сніданок" : "Вечеря";
  const sleeping = p.sleeping;
  return `
    ${S.partner ? "" : `<div class="card"><h3>Запроси половинку 💌</h3>
      <p class="muted" style="margin:0 0 10px">Котика веселіше доглядати удвох.</p>
      <button class="btn block mint" data-action="share-invite">Надіслати запрошення</button></div>`}
    <div class="actions">
      <button class="action ${slotFed ? "done" : ""}" data-action="${slotFed ? "snacks" : "feed"}">
        <span class="ic" style="background:#ffe7c7">🍽</span>
        <span><b>${slotFed ? "Смаколик" : mealName}</b><small>${slotFed ? `${mealName} вже був` : "Безкоштовно, +5 🪙"}</small></span>
      </button>
      <button class="action" data-action="tab" data-tab="play">
        <span class="ic" style="background:#d7f0ff">🎣</span>
        <span><b>Пограти</b><small>Лови рибку</small></span>
      </button>
      <button class="action" data-action="pet-cat">
        <span class="ic" style="background:#ffe0ea">🤍</span>
        <span><b>Погладити</b><small>Або тапни котика</small></span>
      </button>
      <button class="action" data-action="sleep">
        <span class="ic" style="background:#e3e2ff">${sleeping ? "☀️" : "🌙"}</span>
        <span><b>${sleeping ? "Розбудити" : "Спати"}</b><small>${sleeping ? "Енергія відновлюється" : "Відновити енергію"}</small></span>
      </button>
    </div>
    <div class="card">
      <h3>Їжа сьогодні</h3>
      <div class="meals">
        <div class="chip ${m.morning ? "ok" : ""}"><b>${m.morning ? "✓ " : ""}Сніданок</b>${m.morning ? esc(nameOf(m.morning)) : "05:00–15:00"}</div>
        <div class="chip ${m.evening ? "ok" : ""}"><b>${m.evening ? "✓ " : ""}Вечеря</b>${m.evening ? esc(nameOf(m.evening)) : "15:00–05:00"}</div>
      </div>
    </div>
    <div class="card"><h3>Що нового</h3>${eventsList(4)}</div>`;
}

function panelPlay() {
  const c = S.pair.coop;
  const pct = Math.min(100, (c.total / c.goal) * 100);
  const mine = c.by_user[String(S.me.id)]?.total || 0;
  const theirs = S.partner ? c.by_user[String(S.partner.id)]?.total || 0 : 0;
  const myBest = c.by_user[String(S.me.id)]?.best || 0;
  return `
    <div class="card">
      <h3>Спільна ціль дня 🏆</h3>
      <p class="muted" style="margin:0">Наловіть разом ${c.goal} рибок — і отримаєте +40 🪙.${S.partner ? " Мають зіграти обоє!" : ""}</p>
      <div class="progress"><i style="width:${pct}%"></i></div>
      <div class="contrib">
        <span>${esc(S.me.name)}: ${mine} 🐟</span>
        ${S.partner ? `<span>${esc(S.partner.name)}: ${theirs} 🐟</span>` : ""}
        <span>${c.bonus_claimed ? "✅ Виконано!" : `${c.total}/${c.goal}`}</span>
      </div>
    </div>
    <div class="card">
      <h3>Лови рибку 🎣</h3>
      <p class="muted" style="margin:0 0 12px">Води пальцем, щоб ловити рибок. Золота рибка — +3. Огірків ${esc(pet().name)} боїться: −3!${myBest ? ` Твій рекорд сьогодні: ${myBest}.` : ""}</p>
      <button class="btn block" data-action="play" ${S.pair.sleeping ? "disabled" : ""}>${S.pair.sleeping ? `${esc(pet().name)} спить 💤` : "Грати (30 с)"}</button>
    </div>`;
}

const SLOT_NAMES = {
  hat: "Шапки", glasses: "Окуляри", neck: "На шию",
  wallpaper: "Шпалери", floor: "Підлога", scratcher: "Кігтеточка", bed: "Лежанка", plant: "Рослини",
  picture: "Картини", rug: "Килимки", lamp: "Світло", toy: "Іграшки",
};

function catThumb(slot, id) {
  const outfit = { [slot]: id };
  const vb = slot === "neck" ? "40 100 160 160" : "30 -6 180 180";
  return drawCat({ mood: "ok", outfit }).replace('viewBox="0 0 240 260"', `viewBox="${vb}"`);
}

function itemGrid(slot, thumbFn, allowNone) {
  const p = S.pair;
  const items = S.catalog.items.filter(i => i.slot === slot);
  const eq = p.equipped[slot];
  const tiles = items.map(i => {
    const owned = p.owned.includes(i.id);
    return `
      <button class="tile ${eq === i.id ? "on" : ""} ${owned ? "" : "locked"}" data-action="item" data-id="${i.id}" data-slot="${slot}">
        <div class="pic">${thumbFn(i.id)}</div>
        <div class="nm">${esc(i.name)}</div>
        ${owned ? `<div class="tag">${eq === i.id ? "Вдягнено" : "Є"}</div>` : `<div class="price"><i class="coin"></i>${i.price}</div>`}
      </button>`;
  });
  if (allowNone) {
    tiles.unshift(`
      <button class="tile ${eq ? "" : "on"}" data-action="item" data-id="" data-slot="${slot}">
        <div class="pic"><svg viewBox="0 0 24 24" width="40%" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M6 18 18 6"/></svg></div>
        <div class="nm">Нічого</div><div class="tag">&nbsp;</div>
      </button>`);
  }
  return `<div class="grid">${tiles.join("")}</div>`;
}

function slotTabs(slots, current, action) {
  return `<div class="tabs">${slots.map(s => `<button class="${s === current ? "on" : ""}" data-action="${action}" data-slot="${s}">${SLOT_NAMES[s]}</button>`).join("")}</div>`;
}

function panelWardrobe() {
  return slotTabs(["hat", "glasses", "neck"], wardrobeSlot, "wslot") + itemGrid(wardrobeSlot, id => catThumb(wardrobeSlot, id), true);
}

function panelRoom() {
  const slots = ["wallpaper", "floor", "scratcher", "bed", "plant", "picture", "rug", "lamp", "toy"];
  return slotTabs(slots, roomSlot, "rslot") + itemGrid(roomSlot, itemThumb, !["wallpaper", "floor"].includes(roomSlot));
}

function plural(n, one, few, many) {
  const a = n % 10, b = n % 100;
  if (a === 1 && b !== 11) return one;
  if (a >= 2 && a <= 4 && (b < 12 || b > 14)) return few;
  return many;
}

function daysSince(iso) {
  return Math.floor((Date.now() - new Date(iso + "T00:00:00").getTime()) / 86400000);
}

function panelUs() {
  const p = S.pair;
  const bday = p.pet.birthday ? new Date(p.pet.birthday + "T00:00:00").toLocaleDateString("uk-UA", { day: "numeric", month: "long", year: "numeric" }) : "не вказано";
  return `
    ${p.together_since ? `<div class="card" style="text-align:center"><h3 style="margin:0">Разом ${daysSince(p.together_since)} ${plural(daysSince(p.together_since), "день", "дні", "днів")} 💞</h3></div>` : ""}
    <div class="card">
      <h3>${esc(p.pet.name)}</h3>
      <div class="kv"><span>${gw("Котик", "Кицька")}</span><b>${isF() ? "дівчинка" : "хлопчик"}</b></div>
      <div class="kv"><span>День народження</span><b>${esc(bday)}</b></div>
      ${p.pet.age ? `<div class="kv"><span>Вік</span><b>${esc(p.pet.age)}</b></div>` : ""}
      <div class="kv"><span></span><button class="edit" data-action="edit-pet">Редагувати</button></div>
    </div>
    <div class="card">
      <h3>Ми</h3>
      <div class="kv"><span>Ти</span><button class="edit" data-action="rename" data-who="me">${esc(S.me.name)} ✎</button></div>
      ${S.partner ? `<div class="kv"><span>Половинка</span><button class="edit" data-action="rename" data-who="partner">${esc(S.partner.name)} ✎</button></div>` : ""}
    </div>
    ${S.partner ? "" : `<div class="card">
      <h3>Запрошення для половинки</h3>
      <p class="muted" style="margin:0">Надішли посилання або продиктуй код:</p>
      <div class="invite-code">${esc(p.invite_code)}</div>
      <button class="btn block mint" data-action="share-invite">Надіслати запрошення</button>
    </div>`}
    <div class="card"><h3>Історія</h3>${eventsList(20)}</div>
    <p class="muted" style="text-align:center;font-size:13px">Щоранку о 9:00 ${esc(p.pet.name)} надсилає мур-гороскоп у чат з ботом 🔮</p>`;
}

// ================================================================ модалки

function openModal(html, onMount) {
  modalRoot.innerHTML = `<div class="modal-back" data-action="close-modal"><div class="sheet">${html}</div></div>`;
  tg?.BackButton?.show();
  onMount?.(modalRoot.querySelector(".sheet"));
}

function closeModal() {
  modalRoot.innerHTML = "";
  if (!gameRunning) tg?.BackButton?.hide();
}

function openSnacks() {
  const icons = { milk: "🥛", fish: "🐟", treat: "🍪" };
  openModal(`
    <h2>Смаколики</h2>
    <p class="muted" style="margin:-6px 0 12px">Основна їжа двічі на день, а смаколики — коли захочеться побалувати.</p>
    ${S.catalog.snacks.map(s => `
      <button class="snack" data-action="snack" data-id="${s.id}">
        <span class="ic">${icons[s.id] || "🍬"}</span>
        <div><b>${esc(s.name)}</b><small>+${s.satiety} ситість · +${s.happiness} настрій</small></div>
        <span class="coins"><i class="coin"></i>${s.price}</span>
      </button>`).join("")}`);
}

function openRename(who) {
  const cur = who === "me" ? S.me : S.partner;
  openModal(`
    <h2>${who === "me" ? "Як тебе називати?" : "Як ти називаєш половинку?"}</h2>
    <div class="field"><input class="input" id="nick" maxlength="24" placeholder="${esc(cur.first_name)}" value="${esc(cur.nickname || "")}"></div>
    <button class="btn block" data-action="save-nick" data-who="${who}">Зберегти</button>`,
    el => el.querySelector("#nick").focus());
}

// ================================================================ гра

function openGame() {
  if (gameRunning) return;
  gameRunning = true;
  const wrap = document.createElement("div");
  wrap.className = "game";
  wrap.innerHTML = `
    <div class="hud"><span class="pill" id="g-score">🐟 0</span><span class="pill" id="g-time">30</span></div>
    <canvas></canvas>
    <div class="legend"><span>🐟 +1</span><span>✨🐟 +3</span><span>🥒 −3</span></div>`;
  document.body.appendChild(wrap);
  tg?.BackButton?.show();
  tg?.disableVerticalSwipes?.();
  const scoreEl = wrap.querySelector("#g-score"), timeEl = wrap.querySelector("#g-time");
  const game = startFishGame(wrap.querySelector("canvas"), {
    seconds: S.game.seconds,
    outfit: outfitOf(S.pair.equipped),
    onTick: ({ score, left }) => { scoreEl.textContent = `🐟 ${score}`; timeEl.textContent = Math.ceil(left); },
    onEnd: async score => {
      haptic("success");
      const r = await act("game", { score });
      const over = document.createElement("div");
      over.className = "over";
      over.innerHTML = `<div class="card">
        <div class="big">${score} 🐟</div>
        <p>${r ? `+${r.coins} 🪙${r.bonus ? `<br><b>🏆 Спільна ціль виконана! +${r.bonus} 🪙</b>` : ""}` : "Рахунок не зараховано"}</p>
        <div style="display:grid;gap:8px">
          <button class="btn block" data-action="game-again">Ще раз</button>
          <button class="btn block ghost" data-action="game-close">Назад</button>
        </div></div>`;
      wrap.appendChild(over);
    },
  });
  closeGame.current = () => { game.stop(); wrap.remove(); gameRunning = false; tg?.BackButton?.hide(); tg?.enableVerticalSwipes?.(); };
}
function closeGame() { closeGame.current?.(); closeGame.current = null; }

// ================================================================ дії

const PHRASES = {
  hungry: ["Мяу! Де моя миска?", "Животик бурчить…", "Хочу рибку 🐟"],
  sad: ["Пограйтеся зі мною…", "Мені сумно 😿", "Почухайте за вушком?"],
  happy: ["Мрррр 💕", "Я вас люблю!", "Ви найкращі!", "Мур-мур-мур"],
  ok: ["Мур?", "Почухай ще!", "Що робимо?", "Мяу 🙂"],
  sleep: ["Zzz…", "Мрр… ще 5 хвилинок"],
};

function showBubble(text) {
  const stage = document.getElementById("stage");
  stage.querySelector(".bubble")?.remove();
  const b = document.createElement("div");
  b.className = "bubble";
  b.textContent = text;
  stage.appendChild(b);
  setTimeout(() => b.remove(), 2200);
}

function petCat(e) {
  const stage = document.getElementById("stage");
  const cat = stage.querySelector(".cat");
  cat.classList.remove("boop"); void cat.offsetWidth; cat.classList.add("boop");
  haptic("soft");
  const list = PHRASES[S.pair.mood] || PHRASES.ok;
  showBubble(list[Math.floor(Math.random() * list.length)]);
  if (!S.pair.sleeping) {
    const r = stage.getBoundingClientRect();
    const h = document.createElement("div");
    h.className = "heart";
    h.textContent = "💗";
    const x = e?.clientX ? e.clientX - r.left : r.width / 2;
    const y = e?.clientY ? e.clientY - r.top : r.height / 2;
    h.style.left = `${x - 12}px`; h.style.top = `${y - 24}px`;
    stage.appendChild(h);
    setTimeout(() => h.remove(), 1000);
    if (Date.now() - lastPet > 1500) {
      lastPet = Date.now();
      call("pet", {}).then(r => { S = r.state; renderStats(); renderTopbar(); }).catch(() => {});
    }
  }
}

function shareInvite() {
  const code = S.pair.invite_code;
  const link = S.bot_username ? `https://t.me/${S.bot_username}?start=join_${code}` : "";
  const text = `Давай разом доглядати нашого котика 🐱 Код: ${code}`;
  if (link && tg?.openTelegramLink) {
    tg.openTelegramLink(`https://t.me/share/url?url=${encodeURIComponent(link)}&text=${encodeURIComponent(text)}`);
  } else {
    navigator.clipboard?.writeText(link || code);
    toast("Код скопійовано");
  }
}

function confirmBuy(item) {
  return new Promise(res => {
    const msg = `Купити «${item.name}» за ${item.price} 🪙?`;
    if (tg?.showConfirm && tg.initData) tg.showConfirm(msg, ok => res(ok));
    else res(window.confirm(msg));
  });
}

const actions = {
  async create() { await act("pair/create"); },
  async join() {
    const code = document.getElementById("join-code").value.trim();
    if (code.length < 4) return toast("Введи код із запрошення");
    if (await act("pair/join", { code })) {
      haptic("success");
      if (S.pair?.pet.name && !S.me.nickname) openRename("me");
    }
  },
  async "save-setup"() {
    const name = document.getElementById("f-name").value.trim();
    if (!name) return toast("Дайте котику імʼя 🙂");
    const body = {
      pet_name: name,
      pet_gender: document.querySelector("#f-gender .on")?.dataset.g || "m",
      pet_birthday: document.getElementById("f-bday").value || null,
      together_since: document.getElementById("f-together").value || null,
    };
    const nick = document.getElementById("f-nick");
    if (nick) body.my_nickname = nick.value.trim();
    if (await act("setup", body)) { haptic("success"); closeModal(); }
  },
  tab(el) { tab = el.dataset.tab; renderMain(); window.scrollTo({ top: tab === "home" ? 0 : document.getElementById("panel").offsetTop - 80, behavior: "smooth" }); },
  wslot(el) { wardrobeSlot = el.dataset.slot; renderPanel(); },
  rslot(el) { roomSlot = el.dataset.slot; renderPanel(); },
  "pet-cat"(el, e) { petCat(e); },
  async feed() {
    const r = await act("feed");
    if (r) { haptic("success"); showBubble("Ням-ням! 😋"); }
  },
  snacks() { openSnacks(); },
  async snack(el) {
    if (await act("snack", { id: el.dataset.id })) { haptic("success"); closeModal(); showBubble("Смакота! 😻"); }
  },
  async sleep() {
    const on = !S.pair.sleeping;
    if (await act("sleep", { on })) showBubble(on ? "Добраніч… 💤" : "Мяу! Доброго ранку ☀️");
  },
  play() { openGame(); },
  "game-again"() { closeGame(); openGame(); },
  "game-close"() { closeGame(); },
  async item(el) {
    const id = el.dataset.id, slot = el.dataset.slot;
    if (!id) return act("equip", { slot, id: null });
    const item = S.catalog.items.find(i => i.id === id);
    if (S.pair.owned.includes(id)) {
      const off = S.pair.equipped[slot] === id && !["wallpaper", "floor"].includes(slot);
      return act("equip", { slot, id: off ? null : id });
    }
    if (S.pair.coins < item.price) { haptic("error"); return toast(`Не вистачає ${item.price - S.pair.coins} 🪙. Пограйте в «Лови рибку»!`); }
    if (await confirmBuy(item) && await act("buy", { id })) { haptic("success"); toast(`«${item.name}» тепер ваш!`); }
  },
  "share-invite"() { shareInvite(); },
  "edit-pet"() { openModal(`<h2>Про котика</h2>${setupForm({ editing: true })}`); },
  rename(el) { openRename(el.dataset.who); },
  async "save-nick"(el) {
    const nickname = document.getElementById("nick").value.trim();
    if (await act("nickname", { who: el.dataset.who, nickname })) closeModal();
  },
  "close-modal"(el, e) { if (e.target === el) closeModal(); },
};

document.addEventListener("click", e => {
  const seg = e.target.closest(".seg button");
  if (seg) {
    seg.parentElement.querySelectorAll("button").forEach(b => b.classList.toggle("on", b === seg));
    haptic("light");
    return;
  }
  const el = e.target.closest("[data-action]");
  if (!el) return;
  const fn = actions[el.dataset.action];
  if (fn) fn(el, e);
});

// ================================================================ старт

function applyTheme() {
  const dark = tg?.colorScheme === "dark";
  document.body.classList.toggle("dark", dark);
  const bg = getComputedStyle(document.body).getPropertyValue("--bg").trim();
  try { tg?.setHeaderColor?.(bg); tg?.setBackgroundColor?.(bg); tg?.setBottomBarColor?.(bg); } catch { /* старі клієнти */ }
}

async function boot() {
  if (tg) {
    tg.ready();
    tg.expand();
    applyTheme();
    tg.onEvent?.("themeChanged", applyTheme);
    tg.BackButton?.onClick(() => { if (gameRunning) closeGame(); else closeModal(); });
  }
  if (!insideTelegram()) {
    app.innerHTML = `<div class="screen-form"><div class="hero-cat">${drawCat({ mood: "sad" })}</div>
      <h1>Відкрий мене в Telegram</h1><p class="lead">Цей котик живе всередині Telegram-бота 🐾</p></div>`;
    return;
  }
  try {
    S = (await call("state")).state;
  } catch (e) {
    app.innerHTML = `<div class="screen-form"><div class="hero-cat">${drawCat({ mood: "sad" })}</div>
      <h1>Ой…</h1><p class="lead">${esc(e.message)}</p>
      <button class="btn block" onclick="location.reload()">Спробувати ще</button></div>`;
    return;
  }
  render();
  // Другий гравець після приєднання: запитаємо, як його називати (один раз)
  if (S.pair?.pet.name && !S.me.nickname) {
    let asked = false;
    try { asked = localStorage.getItem("asked-nick") === "1"; localStorage.setItem("asked-nick", "1"); } catch { /* приватний режим */ }
    if (!asked) openRename("me");
  }
  setInterval(refresh, 12000);
  document.addEventListener("visibilitychange", refresh);
}

boot();
