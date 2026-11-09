"""Каталог предметів: одяг, кімната, смаколики.

Фронтенд отримує каталог з /api/state, тож ціни й назви живуть лише тут.
Малюнки предметів — у webapp/js/cat.js (одяг) та webapp/js/room.js (кімната).
"""

# kind -> слот, у який предмет "вдягається"
OUTFIT_SLOTS = ("hat", "glasses", "neck")
ROOM_SLOTS = (
    "wallpaper", "floor", "window", "scratcher", "bed",
    "plant", "picture", "rug", "lamp", "toy",
)

ITEMS = [
    # --- одяг ---
    {"id": "bow", "slot": "hat", "name": "Бантик", "price": 20},
    {"id": "flower", "slot": "hat", "name": "Квіточка", "price": 20},
    {"id": "beanie", "slot": "hat", "name": "Шапочка", "price": 35},
    {"id": "party", "slot": "hat", "name": "Святковий ковпак", "price": 40},
    {"id": "cowboy", "slot": "hat", "name": "Ковбойський капелюх", "price": 60},
    {"id": "crown", "slot": "hat", "name": "Корона", "price": 120},
    {"id": "round", "slot": "glasses", "name": "Окуляри розумника", "price": 30},
    {"id": "heart", "slot": "glasses", "name": "Окуляри-сердечка", "price": 45},
    {"id": "sun", "slot": "glasses", "name": "Сонцезахисні", "price": 50},
    {"id": "bell", "slot": "neck", "name": "Нашийник з дзвіночком", "price": 25},
    {"id": "bowtie", "slot": "neck", "name": "Метелик", "price": 35},
    {"id": "heart_neck", "slot": "neck", "name": "Кулон-серце", "price": 45},
    {"id": "scarf", "slot": "neck", "name": "Шарфик", "price": 40},
    # --- кімната ---
    {"id": "wp_cream", "slot": "wallpaper", "name": "Кремові шпалери", "price": 0},
    {"id": "wp_mint", "slot": "wallpaper", "name": "М'ятні шпалери", "price": 30},
    {"id": "wp_pink", "slot": "wallpaper", "name": "Рожеві в горошок", "price": 40},
    {"id": "wp_stripes", "slot": "wallpaper", "name": "Смугасті", "price": 40},
    {"id": "wp_night", "slot": "wallpaper", "name": "Зоряна ніч", "price": 70},
    {"id": "fl_wood", "slot": "floor", "name": "Дерев'яна підлога", "price": 0},
    {"id": "fl_tiles", "slot": "floor", "name": "Плитка", "price": 30},
    {"id": "fl_carpet", "slot": "floor", "name": "Ковролін", "price": 35},
    {"id": "window", "slot": "window", "name": "Вікно", "price": 0},
    {"id": "scratcher", "slot": "scratcher", "name": "Кігтеточка-будиночок", "price": 70},
    {"id": "bed_round", "slot": "bed", "name": "Кругла лежанка", "price": 40},
    {"id": "plant", "slot": "plant", "name": "Монстера", "price": 25},
    {"id": "cactus", "slot": "plant", "name": "Кактус", "price": 20},
    {"id": "pic_hearts", "slot": "picture", "name": "Картина «Ми»", "price": 30},
    {"id": "pic_fish", "slot": "picture", "name": "Картина з рибкою", "price": 30},
    {"id": "rug_round", "slot": "rug", "name": "Круглий килимок", "price": 30},
    {"id": "rug_heart", "slot": "rug", "name": "Килимок-серце", "price": 40},
    {"id": "lamp", "slot": "lamp", "name": "Торшер", "price": 30},
    {"id": "garland", "slot": "lamp", "name": "Гірлянда", "price": 50},
    {"id": "yarn", "slot": "toy", "name": "Клубок", "price": 15},
    {"id": "mouse", "slot": "toy", "name": "Іграшкова мишка", "price": 15},
]

# Смаколики можна давати будь-коли за монетки (на додачу до 2 основних прийомів їжі)
SNACKS = [
    {"id": "milk", "name": "Молочко", "price": 8, "satiety": 12, "happiness": 4},
    {"id": "fish", "name": "Рибка", "price": 15, "satiety": 22, "happiness": 6},
    {"id": "treat", "name": "Ласощі", "price": 12, "satiety": 6, "happiness": 14},
]

ITEMS_BY_ID = {i["id"]: i for i in ITEMS}
SNACKS_BY_ID = {s["id"]: s for s in SNACKS}

STARTER_OWNED = ["wp_cream", "fl_wood", "window"]
STARTER_EQUIPPED = {"wallpaper": "wp_cream", "floor": "fl_wood", "window": "window"}
