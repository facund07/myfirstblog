"""Ігрова логіка: стани котика, годування, міні-гра, магазин.

Тут немає HTTP чи Telegram — лише правила гри, щоб їх легко тестувати.
"""

import os
import secrets
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from . import catalog
from .db import DB

TZ = ZoneInfo(os.environ.get("TZ_NAME", "Europe/Kyiv"))

# Швидкість зміни показників за годину
SATIETY_DECAY = 4.0       # 100 -> ~50 за 12 год: якраз два прийоми їжі на день
HAPPINESS_DECAY = 2.5
ENERGY_DECAY = 2.0
ENERGY_SLEEP_GAIN = 18.0

MEAL_SATIETY = 55
MEAL_HAPPINESS = 6
MEAL_COINS = 5

PET_HAPPINESS = 2.5

GAME_SECONDS = 30
GAME_MAX_SCORE = 90        # більше за 30 с чесно не наловиш
GAME_MIN_INTERVAL = 20     # секунд між іграми одного гравця
GAME_ENERGY_COST = 8
GAME_MIN_ENERGY = 10
COOP_GOAL = 60             # спільна денна ціль (рибок на двох)
COOP_BONUS = 40


class GameError(Exception):
    """Помилка, яку можна показати гравцю."""


def clamp(v, lo=0.0, hi=100.0):
    return max(lo, min(hi, v))


def now_local(ts: float | None = None) -> datetime:
    return datetime.fromtimestamp(ts if ts is not None else time.time(), TZ)


def meal_slot(dt: datetime) -> tuple[str, str]:
    """Повертає (день, слот). Сніданок 05:00–14:59, вечеря 15:00–04:59."""
    if dt.hour < 5:
        return (dt.date() - timedelta(days=1)).isoformat(), "evening"
    return dt.date().isoformat(), ("morning" if dt.hour < 15 else "evening")


def g(pair: dict, masc: str, fem: str) -> str:
    return fem if pair.get("pet_gender") == "f" else masc


def display_name(user: dict) -> str:
    return (user.get("nickname") or user.get("first_name") or "Хтось").strip()


def new_invite_code() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(6))


# ------------------------------------------------------------------ стани

def tick(db: DB, pair: dict, now: float | None = None) -> dict:
    """Застосовує зміну показників з моменту останнього оновлення."""
    now = now or time.time()
    hours = max(0.0, (now - pair["last_tick"]) / 3600)
    if hours < 1 / 120:  # частіше ніж раз на 30 с — не рахуємо
        return pair
    pair["satiety"] = clamp(pair["satiety"] - SATIETY_DECAY * hours)
    pair["happiness"] = clamp(pair["happiness"] - HAPPINESS_DECAY * hours * (1.6 if pair["satiety"] < 25 else 1))
    if pair["sleeping"]:
        pair["energy"] = clamp(pair["energy"] + ENERGY_SLEEP_GAIN * hours)
        if pair["energy"] >= 100:
            pair["sleeping"] = 0  # виспався — прокидається сам
    else:
        pair["energy"] = clamp(pair["energy"] - ENERGY_DECAY * hours)
    pair["last_tick"] = now
    db.save_pair(pair, "satiety", "happiness", "energy", "sleeping", "last_tick")
    return pair


def mood(pair: dict) -> str:
    if pair["sleeping"]:
        return "sleep"
    if pair["satiety"] < 30:
        return "hungry"
    if pair["happiness"] < 30 or pair["energy"] < 10:
        return "sad"
    if pair["happiness"] >= 70 and pair["satiety"] >= 50:
        return "happy"
    return "ok"


def meals_today(db: DB, pair_id: int, now: float | None = None) -> dict:
    day, slot = meal_slot(now_local(now))
    rows = db.all("SELECT slot, fed_by FROM meals WHERE pair_id=? AND day=?", pair_id, day)
    fed = {r["slot"]: r["fed_by"] for r in rows}
    return {"day": day, "current": slot, "morning": fed.get("morning"), "evening": fed.get("evening")}


def coop_today(db: DB, pair_id: int, now: float | None = None) -> dict:
    day = now_local(now).date().isoformat()
    rows = db.all("SELECT tg_id, best, total, games FROM scores WHERE pair_id=? AND day=?", pair_id, day)
    total = sum(r["total"] for r in rows)
    pair = db.get_pair(pair_id)
    return {
        "day": day,
        "goal": COOP_GOAL,
        "total": total,
        "by_user": {str(r["tg_id"]): r for r in rows},
        "bonus_claimed": pair["flags"].get("coop_day") == day,
    }


# ------------------------------------------------------------------ пара

def create_pair(db: DB, user: dict) -> dict:
    if user.get("pair_id"):
        raise GameError("У тебе вже є котик 🐱")
    for _ in range(10):
        code = new_invite_code()
        if not db.pair_by_code(code):
            break
    pid = db.create_pair(code, time.time(), list(catalog.STARTER_OWNED), dict(catalog.STARTER_EQUIPPED))
    db.run("UPDATE users SET pair_id=? WHERE tg_id=?", pid, user["tg_id"])
    db.add_event(pid, time.time(), f"🏠 {display_name(user)} створює дім для котика")
    return db.get_pair(pid)


def join_pair(db: DB, user: dict, code: str) -> dict:
    pair = db.pair_by_code(code or "")
    if not pair:
        raise GameError("Такого коду немає. Перевір, будь ласка 🙂")
    if user.get("pair_id") == pair["id"]:
        return pair
    if user.get("pair_id"):
        raise GameError("Ти вже в іншій парі")
    if len(db.members(pair["id"])) >= 2:
        raise GameError("У цього котика вже двоє господарів")
    db.run("UPDATE users SET pair_id=? WHERE tg_id=?", pair["id"], user["tg_id"])
    db.add_event(pair["id"], time.time(), f"💞 {display_name(user)} приєднується! Тепер вас двоє")
    return pair


def setup_pet(db: DB, pair: dict, name: str, birthday: str | None, gender: str | None,
              together_since: str | None = None) -> dict:
    name = (name or "").strip()[:24]
    if not name:
        raise GameError("Дайте котику ім'я 🙂")
    for d in (birthday, together_since):
        if d:
            try:
                if date.fromisoformat(d) > now_local().date():
                    raise GameError("Дата не може бути в майбутньому")
            except ValueError:
                raise GameError("Неправильна дата")
    first_time = not pair.get("pet_name")
    pair["pet_name"] = name
    pair["pet_birthday"] = birthday or None
    pair["pet_gender"] = gender if gender in ("m", "f") else "m"
    pair["together_since"] = together_since or None
    db.save_pair(pair, "pet_name", "pet_birthday", "pet_gender", "together_since")
    if first_time:
        db.add_event(pair["id"], time.time(), f"🐱 У вас {g(pair, 'з’явився', 'з’явилась')} {name}!")
    return pair


def set_nickname(db: DB, target: dict, nickname: str):
    nickname = (nickname or "").strip()[:24]
    db.run("UPDATE users SET nickname=? WHERE tg_id=?", nickname or None, target["tg_id"])


# ------------------------------------------------------------------ дії

def feed_meal(db: DB, pair: dict, user: dict, now: float | None = None) -> dict:
    now = now or time.time()
    if pair["sleeping"]:
        raise GameError(f"{pair['pet_name']} спить. Розбудіть, щоб погодувати")
    day, slot = meal_slot(now_local(now))
    if db.one("SELECT 1 AS x FROM meals WHERE pair_id=? AND day=? AND slot=?", pair["id"], day, slot):
        label = "Сніданок" if slot == "morning" else "Вечерю"
        raise GameError(f"{label} вже дали. Можна дати смаколик 😉")
    db.run("INSERT INTO meals (pair_id, day, slot, fed_by, ts) VALUES (?, ?, ?, ?, ?)",
           pair["id"], day, slot, user["tg_id"], now)
    pair["satiety"] = clamp(pair["satiety"] + MEAL_SATIETY)
    pair["happiness"] = clamp(pair["happiness"] + MEAL_HAPPINESS)
    pair["coins"] += MEAL_COINS
    db.save_pair(pair, "satiety", "happiness", "coins")
    label = "сніданком" if slot == "morning" else "вечерею"
    text = f"🍽 {display_name(user)} годує {g(pair, 'котика', 'кицю')} {label}"
    db.add_event(pair["id"], now, text)
    return {"slot": slot, "text": text}


def give_snack(db: DB, pair: dict, user: dict, snack_id: str) -> dict:
    s = catalog.SNACKS_BY_ID.get(snack_id)
    if not s:
        raise GameError("Невідомий смаколик")
    if pair["sleeping"]:
        raise GameError(f"{pair['pet_name']} спить 💤")
    if pair["satiety"] >= 98:
        raise GameError(f"{pair['pet_name']} вже {g(pair, 'наївся', 'наїлась')} 😸")
    if pair["coins"] < s["price"]:
        raise GameError("Не вистачає монеток 🪙")
    pair["coins"] -= s["price"]
    pair["satiety"] = clamp(pair["satiety"] + s["satiety"])
    pair["happiness"] = clamp(pair["happiness"] + s["happiness"])
    db.save_pair(pair, "coins", "satiety", "happiness")
    db.add_event(pair["id"], time.time(), f"🐟 {display_name(user)} пригощає: {s['name'].lower()}")
    return {}


def pet(db: DB, pair: dict) -> dict:
    pair["happiness"] = clamp(pair["happiness"] + PET_HAPPINESS)
    db.save_pair(pair, "happiness")
    return {}


def set_sleep(db: DB, pair: dict, user: dict, on: bool) -> dict:
    pair["sleeping"] = 1 if on else 0
    db.save_pair(pair, "sleeping")
    if on:
        db.add_event(pair["id"], time.time(), f"🌙 {display_name(user)} вкладає {g(pair, 'котика', 'кицю')} спати")
    return {}


def finish_game(db: DB, pair: dict, user: dict, score: int, now: float | None = None) -> dict:
    now = now or time.time()
    try:
        score = int(score)
    except (TypeError, ValueError):
        raise GameError("Дивний рахунок")
    score = max(0, min(GAME_MAX_SCORE, score))
    day = now_local(now).date().isoformat()
    row = db.one("SELECT * FROM scores WHERE pair_id=? AND day=? AND tg_id=?", pair["id"], day, user["tg_id"])
    if row and now - row["last_ts"] < GAME_MIN_INTERVAL:
        raise GameError("Котик ще відпочиває після гри, зачекай трохи")
    if pair["energy"] < GAME_MIN_ENERGY:
        raise GameError(f"{pair['pet_name']} дуже {g(pair, 'втомився', 'втомилась')}. Покладіть спати 💤")
    db.run(
        """INSERT INTO scores (pair_id, day, tg_id, best, total, games, last_ts) VALUES (?, ?, ?, ?, ?, 1, ?)
           ON CONFLICT(pair_id, day, tg_id) DO UPDATE SET
             best=max(best, excluded.best), total=total+excluded.total, games=games+1, last_ts=excluded.last_ts""",
        pair["id"], day, user["tg_id"], score, score, now,
    )
    coins = score // 3
    pair["coins"] += coins
    pair["happiness"] = clamp(pair["happiness"] + 6 + score / 10)
    pair["energy"] = clamp(pair["energy"] - GAME_ENERGY_COST)
    db.save_pair(pair, "coins", "happiness", "energy")
    db.add_event(pair["id"], now, f"🎣 {display_name(user)} ловить {score} 🐟 у грі")

    coop = coop_today(db, pair["id"], now)
    bonus = 0
    members = db.members(pair["id"])
    both_played = len(coop["by_user"]) >= 2 or len(members) < 2
    if coop["total"] >= COOP_GOAL and both_played and not coop["bonus_claimed"]:
        bonus = COOP_BONUS
        pair["coins"] += bonus
        pair["flags"]["coop_day"] = day
        db.save_pair(pair, "coins", "flags")
        db.add_event(pair["id"], now, f"🏆 Спільна ціль дня виконана! +{bonus} 🪙")
    return {"coins": coins, "bonus": bonus, "score": score}


def buy(db: DB, pair: dict, user: dict, item_id: str) -> dict:
    item = catalog.ITEMS_BY_ID.get(item_id)
    if not item:
        raise GameError("Такого предмета немає")
    if item_id in pair["owned"]:
        raise GameError("Вже є 🙂")
    if pair["coins"] < item["price"]:
        raise GameError("Не вистачає монеток 🪙")
    pair["coins"] -= item["price"]
    pair["owned"].append(item_id)
    pair["equipped"][item["slot"]] = item_id  # одразу вдягаємо/ставимо
    db.save_pair(pair, "coins", "owned", "equipped")
    db.add_event(pair["id"], time.time(), f"🛍 {display_name(user)} купує «{item['name']}»")
    return {}


def equip(db: DB, pair: dict, slot: str, item_id: str | None) -> dict:
    if slot not in catalog.OUTFIT_SLOTS + catalog.ROOM_SLOTS:
        raise GameError("Невідомий слот")
    if item_id:
        item = catalog.ITEMS_BY_ID.get(item_id)
        if not item or item["slot"] != slot or item_id not in pair["owned"]:
            raise GameError("Цього предмета у вас немає")
        pair["equipped"][slot] = item_id
    else:
        if slot in ("wallpaper", "floor"):
            raise GameError("Без шпалер і підлоги ніяк 🙂")
        pair["equipped"].pop(slot, None)
    db.save_pair(pair, "equipped")
    return {}
