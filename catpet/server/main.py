"""Мур-дім: кооперативний котик-тамагочі для Telegram.

Один процес:
  * aiohttp — роздає Mini App (папка webapp/) і JSON API (/api/*)
  * aiogram — бот (long polling): /start, запрошення, сповіщення
  * планувальник — передбачення о 9:00 та нагадування про їжу

Запуск:  python -m server.main   (з папки catpet/)
"""

import asyncio
import logging
import os
import time
from datetime import date
from pathlib import Path
from urllib.parse import unquote

from aiohttp import web

from . import catalog, game, predictions
from .auth import AuthError, validate_init_data
from .db import DB
from .game import GameError, display_name

log = logging.getLogger("catpet")

ROOT = Path(__file__).resolve().parent.parent
WEBAPP_DIR = ROOT / "webapp"


def load_dotenv(path: Path):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_dotenv(ROOT / ".env")

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
WEBAPP_URL = os.environ.get("WEBAPP_URL", "").rstrip("/")
PORT = int(os.environ.get("PORT", "8080"))
DB_PATH = os.environ.get("DB_PATH", str(ROOT / "data" / "catpet.db"))
DEV_MODE = os.environ.get("DEV_MODE") == "1"
PREDICTION_HOUR = int(os.environ.get("PREDICTION_HOUR", "9"))

db = DB(DB_PATH)
bot = None          # aiogram.Bot, якщо є токен
BOT_USERNAME = os.environ.get("BOT_USERNAME", "")


# ====================================================================== API

def authenticate(request: web.Request) -> dict:
    header = request.headers.get("Authorization", "")
    scheme, _, value = header.partition(" ")
    if scheme == "tma" and BOT_TOKEN:
        try:
            data = validate_init_data(value, BOT_TOKEN)
        except AuthError as e:
            raise web.HTTPUnauthorized(text=f'{{"error": "auth: {e}"}}', content_type="application/json")
        u = data.get("user") or {}
        if not u.get("id"):
            raise web.HTTPUnauthorized(text='{"error": "no user"}', content_type="application/json")
        return db.upsert_user(int(u["id"]), u.get("first_name", ""), u.get("username"))
    if scheme == "dev" and DEV_MODE:
        # dev <id>:<ім'я> — лише для локальної розробки в браузері
        uid, _, name = value.partition(":")
        return db.upsert_user(int(uid), unquote(name) or f"Dev{uid}", None)
    raise web.HTTPUnauthorized(text='{"error": "Відкрий застосунок через Telegram"}', content_type="application/json")


def user_view(u: dict | None):
    if not u:
        return None
    return {"id": u["tg_id"], "name": display_name(u), "first_name": u["first_name"], "nickname": u["nickname"]}


def build_state(user: dict) -> dict:
    state = {
        "me": user_view(user),
        "partner": None,
        "pair": None,
        "catalog": {"items": catalog.ITEMS, "snacks": catalog.SNACKS},
        "bot_username": BOT_USERNAME,
        "server_time": time.time(),
        "game": {"seconds": game.GAME_SECONDS, "min_energy": game.GAME_MIN_ENERGY},
    }
    if not user.get("pair_id"):
        return state
    pair = game.tick(db, db.get_pair(user["pair_id"]))
    members = db.members(pair["id"])
    partner = next((m for m in members if m["tg_id"] != user["tg_id"]), None)
    state["partner"] = user_view(partner)
    age = None
    if pair["pet_birthday"]:
        age = predictions.age_text(date.fromisoformat(pair["pet_birthday"]), game.now_local().date())
    state["pair"] = {
        "invite_code": pair["invite_code"],
        "pet": {"name": pair["pet_name"], "birthday": pair["pet_birthday"], "gender": pair["pet_gender"], "age": age},
        "together_since": pair["together_since"],
        "coins": pair["coins"],
        "stats": {k: round(pair[k], 1) for k in ("satiety", "happiness", "energy")},
        "sleeping": bool(pair["sleeping"]),
        "mood": game.mood(pair),
        "owned": pair["owned"],
        "equipped": pair["equipped"],
        "meals": game.meals_today(db, pair["id"]),
        "coop": game.coop_today(db, pair["id"]),
        "events": db.events(pair["id"]),
    }
    return state


def api(handler):
    """Обгортка: автентифікація, завантаження пари, помилки гри -> 400."""

    async def wrapped(request: web.Request):
        user = authenticate(request)
        body = {}
        if request.method == "POST" and request.can_read_body:
            try:
                body = await request.json()
            except Exception:
                body = {}
        try:
            result = await handler(request, user, body)
        except GameError as e:
            return web.json_response({"error": str(e)}, status=400)
        user = db.get_user(user["tg_id"])
        return web.json_response({"ok": True, "result": result or {}, "state": build_state(user)})

    return wrapped


def require_pair(user: dict) -> dict:
    if not user.get("pair_id"):
        raise GameError("Спочатку створіть дім для котика")
    return game.tick(db, db.get_pair(user["pair_id"]))


@api
async def h_state(request, user, body):
    return {}


@api
async def h_pair_create(request, user, body):
    game.create_pair(db, user)
    return {}


@api
async def h_pair_join(request, user, body):
    pair = game.join_pair(db, user, body.get("code", ""))
    notify(pair["id"], f"💞 {display_name(user)} приєднується до вашого дому!", exclude=user["tg_id"])
    return {}


@api
async def h_setup(request, user, body):
    pair = require_pair(user)
    game.setup_pet(db, pair, body.get("pet_name"), body.get("pet_birthday") or None,
                   body.get("pet_gender"), body.get("together_since") or None)
    if "my_nickname" in body:
        game.set_nickname(db, user, body.get("my_nickname"))
    return {}


@api
async def h_nickname(request, user, body):
    """Змінити ім'я собі або половинці (who = "me" | "partner")."""
    target = user
    if body.get("who") == "partner":
        if not user.get("pair_id"):
            raise GameError("Ще немає половинки 🙂")
        target = next((m for m in db.members(user["pair_id"]) if m["tg_id"] != user["tg_id"]), None)
        if not target:
            raise GameError("Половинка ще не приєдналась")
    game.set_nickname(db, target, body.get("nickname", ""))
    return {}


@api
async def h_feed(request, user, body):
    pair = require_pair(user)
    r = game.feed_meal(db, pair, user)
    notify(pair["id"], r["text"] + " 😸", exclude=user["tg_id"], button=False)
    return r


@api
async def h_snack(request, user, body):
    return game.give_snack(db, require_pair(user), user, body.get("id"))


@api
async def h_pet(request, user, body):
    return game.pet(db, require_pair(user))


@api
async def h_sleep(request, user, body):
    return game.set_sleep(db, require_pair(user), user, bool(body.get("on")))


@api
async def h_game(request, user, body):
    pair = require_pair(user)
    r = game.finish_game(db, pair, user, body.get("score"))
    if r["bonus"]:
        notify(pair["id"], f"🏆 Ви разом виконали спільну ціль дня в «Лови рибку»! +{r['bonus']} 🪙", button=False)
    return r


@api
async def h_buy(request, user, body):
    return game.buy(db, require_pair(user), user, body.get("id"))


@api
async def h_equip(request, user, body):
    return game.equip(db, require_pair(user), body.get("slot"), body.get("id"))


@web.middleware
async def no_cache(request, handler):
    resp = await handler(request)
    if not request.path.startswith("/api/"):
        # Telegram агресивно кешує WebView — віддаємо завжди свіжу версію
        resp.headers["Cache-Control"] = "no-cache"
    return resp


async def index(request):
    return web.FileResponse(WEBAPP_DIR / "index.html")


async def health(request):
    return web.json_response({"ok": True})


def make_app() -> web.Application:
    app = web.Application(middlewares=[no_cache])
    app.router.add_get("/", index)
    app.router.add_get("/health", health)
    app.router.add_get("/api/state", h_state)
    for path, h in [
        ("pair/create", h_pair_create), ("pair/join", h_pair_join), ("setup", h_setup),
        ("nickname", h_nickname), ("feed", h_feed), ("snack", h_snack), ("pet", h_pet),
        ("sleep", h_sleep), ("game", h_game), ("buy", h_buy), ("equip", h_equip),
    ]:
        app.router.add_post(f"/api/{path}", h)
    app.router.add_static("/", WEBAPP_DIR, show_index=False)
    return app


# ====================================================================== бот

def open_button(text="🐱 Відкрити котика"):
    from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

    if not WEBAPP_URL.startswith("https://"):
        return None
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=text, web_app=WebAppInfo(url=WEBAPP_URL))]])


async def send(chat_id: int, text: str, button=True):
    if not bot:
        log.info("[no bot] -> %s: %s", chat_id, text)
        return
    try:
        await bot.send_message(chat_id, text, reply_markup=open_button() if button else None)
    except Exception as e:  # користувач заблокував бота тощо
        log.warning("send to %s failed: %s", chat_id, e)


def notify(pair_id: int, text: str, exclude: int | None = None, button=True):
    for m in db.members(pair_id):
        if m["tg_id"] != exclude:
            asyncio.get_running_loop().create_task(send(m["tg_id"], text, button))


def setup_bot():
    from aiogram import Bot, Dispatcher
    from aiogram.filters import Command, CommandObject, CommandStart
    from aiogram.types import Message

    global bot
    bot = Bot(BOT_TOKEN)
    dp = Dispatcher()

    @dp.message(CommandStart())
    async def start(m: Message, command: CommandObject):
        user = db.upsert_user(m.from_user.id, m.from_user.first_name, m.from_user.username)
        arg = (command.args or "").strip()
        if arg.startswith("join_"):
            try:
                pair = game.join_pair(db, user, arg[5:])
                notify(pair["id"], f"💞 {display_name(user)} приєднується до вашого дому!", exclude=user["tg_id"])
                await m.answer("💞 Готово! Ви тепер разом доглядаєте котика. Тисни кнопку 👇",
                               reply_markup=open_button())
                return
            except GameError as e:
                await m.answer(f"😿 {e}")
        await m.answer(
            "Мур! Я — ваш спільний котик 🐱\n\n"
            "Годуйте мене двічі на день, грайте зі мною, вдягайте й облаштовуйте мою кімнату — "
            "удвох з половинкою. А щоранку о 9:00 я надсилатиму вам мур-гороскоп 🔮\n\n"
            "Тисни кнопку, щоб почати 👇",
            reply_markup=open_button(),
        )

    @dp.message(Command("cat", "status"))
    async def status(m: Message):
        user = db.upsert_user(m.from_user.id, m.from_user.first_name, m.from_user.username)
        if not user.get("pair_id"):
            await m.answer("У тебе ще немає котика. Тисни /start 🙂")
            return
        pair = game.tick(db, db.get_pair(user["pair_id"]))
        meals = game.meals_today(db, pair["id"])
        bar = lambda v: "🟩" * round(v / 20) + "⬜" * (5 - round(v / 20))
        await m.answer(
            f"🐱 {pair['pet_name'] or 'Котик'}\n"
            f"Ситість  {bar(pair['satiety'])}\n"
            f"Настрій  {bar(pair['happiness'])}\n"
            f"Енергія  {bar(pair['energy'])}\n\n"
            f"Сніданок: {'✅' if meals['morning'] else '—'}   Вечеря: {'✅' if meals['evening'] else '—'}\n"
            f"Монетки: {pair['coins']} 🪙",
            reply_markup=open_button(),
        )

    @dp.message(Command("help"))
    async def help_(m: Message):
        await m.answer("/start — відкрити котика\n/cat — як там котик\n"
                       "Запросити половинку можна в застосунку: вкладка «Ми».")

    return dp


async def configure_bot():
    from aiogram.types import BotCommand, MenuButtonWebApp, WebAppInfo

    global BOT_USERNAME
    me = await bot.get_me()
    BOT_USERNAME = me.username
    await bot.set_my_commands([
        BotCommand(command="start", description="Відкрити котика"),
        BotCommand(command="cat", description="Як там котик?"),
        BotCommand(command="help", description="Допомога"),
    ])
    if WEBAPP_URL.startswith("https://"):
        await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(text="🐱 Котик", web_app=WebAppInfo(url=WEBAPP_URL)))
    else:
        log.warning("WEBAPP_URL має бути https:// — інакше Telegram не відкриє Mini App")
    log.info("Бот @%s готовий", BOT_USERNAME)


# ================================================================ планувальник

def scheduler_step(now: float | None = None) -> list[tuple[int, str]]:
    """Перевіряє, кому що надіслати. Повертає [(pair_id, text)] — для тестів."""
    sent = []
    dt = game.now_local(now)
    today = dt.date()
    for pair in db.all_pairs():
        if not pair["pet_name"]:
            continue
        flags = pair["flags"]
        changed = False
        members = db.members(pair["id"])
        names = [display_name(m) for m in members]

        if dt.hour >= PREDICTION_HOUR and flags.get("pred_day") != today.isoformat():
            text = "🔮 Мур-гороскоп на сьогодні\n\n" + predictions.render(
                pair["id"], today, names, pair["pet_name"], pair["pet_gender"])
            bd = pair["pet_birthday"]
            if bd and bd[5:] == today.isoformat()[5:] and flags.get("bday_day") != today.isoformat():
                age = predictions.age_text(date.fromisoformat(bd), today)
                text = predictions.BIRTHDAY.format(age=age) + "\n\n" + text
                pair["coins"] += 50
                flags["bday_day"] = today.isoformat()
                db.save_pair(pair, "coins")
            flags["pred_day"] = today.isoformat()
            changed = True
            sent.append((pair["id"], text))

        day, slot = game.meal_slot(dt)
        meals = game.meals_today(db, pair["id"], now)
        reminders = [("morning", 12, 15, "🥺 Мур… а сніданок буде? Я чекаю біля миски."),
                     ("evening", 20, 24, "🌙 Вже вечір, а вечері ще не було… мяу?")]
        for s, h_from, h_to, msg in reminders:
            key = f"remind_{s}"
            if (slot == s and h_from <= dt.hour < h_to and not meals[s]
                    and flags.get(key) != day and not pair["sleeping"]):
                flags[key] = day
                changed = True
                sent.append((pair["id"], msg))

        if changed:
            db.save_pair(pair, "flags")
    return sent


async def scheduler_loop():
    while True:
        try:
            for pair_id, text in scheduler_step():
                notify(pair_id, text)
        except Exception:
            log.exception("scheduler error")
        await asyncio.sleep(30)


# ====================================================================== старт

async def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    runner = web.AppRunner(make_app())
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", PORT).start()
    log.info("Mini App: http://localhost:%s  (публічно: %s)", PORT, WEBAPP_URL or "—")

    tasks = [asyncio.create_task(scheduler_loop())]
    if BOT_TOKEN:
        dp = setup_bot()
        await configure_bot()
        tasks.append(asyncio.create_task(dp.start_polling(bot, handle_signals=False)))
    elif DEV_MODE:
        log.warning("BOT_TOKEN не задано — працює лише веб у DEV_MODE")
    else:
        raise SystemExit("Задай BOT_TOKEN у .env (або DEV_MODE=1 для локальної розробки)")
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
