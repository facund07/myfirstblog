"""Налаштування бота: значення за замовчуванням + config.json поруч зі скриптами."""
import copy
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
TEMPLATES_DIR = BASE_DIR / "templates"
SCREENSHOTS_DIR = BASE_DIR / "screenshots"
LOG_PATH = BASE_DIR / "bot_log.txt"

DEFAULTS = {
    # 1 = основний монітор
    "monitor": 1,
    # розмір екрана під час калібрування (заповнює calibrate.py)
    "screen_size": None,
    # шлях до tesseract.exe; порожньо = знайти автоматично
    "tesseract_cmd": "",
    # бот натискає клавіші лише коли активне вікно гри з такою назвою
    "game_window_title": "Grand Theft Auto",
    "keys": {
        "hit": "enter",        # Ще карту
        "stand": "space",      # Достатньо
        "double": "tab",       # Подвоїти
        "bet_up": "right",     # збільшити ставку
        "bet_down": "left",    # зменшити ставку
        "place_bet": "enter",  # Зробити ставку
    },
    # [x, y, ширина, висота] у пікселях екрана — заповнює calibrate.py
    "regions": {
        "player_total": None,  # плашка «У вас: N»
        "dealer_total": None,  # плашка «Дилер: N»
        "player_cards": None,  # де лежать твої карти
        "bet_amount": None,    # число «Ви ставите»
        "balance": None,       # баланс фішок
    },
    # {"region": [x, y, w, h], "file": "templates/turn.png", "threshold": 0.75}
    "templates": {
        "bet": None,     # «Зробити ставку» — фаза ставки
        "turn": None,    # «Ще карту» — мій хід
        "double": None,  # «Подвоїти» — можна подвоїти
    },
    "match_threshold": 0.75,
    # наскільки далеко від запам'ятованого місця шукати кнопку (по x, по y)
    "search_margin": [300, 40],

    # --- ставки ---
    # true — бот сам натискає «Зробити ставку»; false — ставиш ти, бот грає руку
    "auto_bet": True,
    # бажана ставка (0 — не чіпати те, що виставлено в грі)
    "target_bet": 0,
    # зупинитися, якщо баланс опустився нижче (0 — вимкнено)
    "stop_if_balance_below": 0,
    # зупинитися, якщо баланс піднявся вище (0 — вимкнено)
    "stop_if_balance_above": 0,
    # зупинитися після стількох роздач (0 — без обмеження)
    "max_hands": 0,

    # --- правила столу ---
    # на столі написано «DEALER MUST STAND ON 17» → false
    "dealer_hits_soft_17": False,

    # --- таймінги, секунди ---
    "delay_before_action": [0.5, 1.2],
    "key_hold": [0.05, 0.12],
    "action_timeout": 4.0,
    "stable_delay": 0.25,
    "tick": 0.1,
    # якщо гра довго не показує ні ставку, ні мій хід — зберегти скріншот
    "unknown_screen_after": 90,
    # повторити «Зробити ставку», якщо фаза ставки не зникла за стільки секунд
    "bet_retry_after": 10,

    # --- чутливість до появи нової карти ---
    "cards_change_threshold": 8.0,
    "cards_settle_threshold": 3.0,
}


def _merge(base, extra):
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _merge(base[key], value)
        else:
            base[key] = value
    return base


def load_config(path=CONFIG_PATH):
    cfg = copy.deepcopy(DEFAULTS)
    path = Path(path)
    if path.exists():
        with open(path, encoding="utf-8") as f:
            _merge(cfg, json.load(f))
    return cfg


def save_config(cfg, path=CONFIG_PATH):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
