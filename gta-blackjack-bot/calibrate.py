"""Калібрування: показуєш боту, де на ТВОЄМУ екрані кнопки й числа.

Два знімки екрана (F9 у грі): фаза ставки і твій хід. На кожному обводиш мишкою
потрібні місця. Потім бот одразу перевіряє, що все читається.

  python calibrate.py                                  — звичайний режим (F9 у грі)
  python calibrate.py --image-a bet.png --image-b turn.png   — зі збережених скріншотів
"""
import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

import config as C
import vision
from strategy import ACTION_NAMES, decide

WIN = "BlackJack bot - calibration"

STEPS_BET = [
    dict(name="bet", kind="template", required=True, refine=True, lines=[
        "Обведи кнопку «↵ Зробити ставку» (значок + напис) — щільно, без зайвого.",
    ]),
    dict(name="bet_amount", kind="region", required=False, refine=True, lines=[
        "Обведи ЧИСЛО ставки після «Ви ставите» (напр. 500) — лише цифри, з запасом праворуч.",
        "Необов'язково: потрібне, щоб бот сам виставляв суму ставки.",
    ]),
    dict(name="balance", kind="region", required=False, refine=True, lines=[
        "Обведи свій БАЛАНС унизу ліворуч — лише ЦИФРИ (без значка фішки), з запасом праворуч.",
        "Необов'язково: для статистики та автозупинки.",
    ]),
]

STEPS_TURN = [
    dict(name="turn", kind="template", required=True, refine=True, lines=[
        "Обведи кнопку «↵ Ще карту» (значок + напис) — щільно.",
    ]),
    dict(name="double", kind="template", required=False, refine=True, lines=[
        "Обведи кнопку «Tab Подвоїти» — щільно.",
        "Бажано: так бот бачить, коли подвоєння доступне.",
    ]),
    dict(name="player_total", kind="region", required=True, refine=True, lines=[
        "Обведи плашку «У вас: 18» ЦІЛКОМ, з маленьким запасом навколо.",
    ]),
    dict(name="dealer_total", kind="region", required=True, refine=True, lines=[
        "Обведи плашку «Дилер: 5» ЦІЛКОМ, з маленьким запасом навколо.",
    ]),
    dict(name="player_cards", kind="region", required=False, refine=False, lines=[
        "Обведи місце, де лежать ТВОЇ карти, із запасом вгору та вбік на ще 3–4 карти.",
        "Бажано: так бот помічає кожну нову карту.",
    ]),
]


# ------------------------------------------------------------------ малювання

def _font(size):
    from PIL import ImageFont

    for path in (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                 "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def with_banner(img, lines):
    """Додає зверху темну смугу з текстом інструкції (кирилиця через Pillow)."""
    from PIL import Image, ImageDraw

    font = _font(20)
    bh = 14 + 28 * len(lines)
    canvas = np.zeros((img.shape[0] + bh, max(img.shape[1], 900), 3), np.uint8)
    canvas[:] = (30, 30, 30)
    canvas[bh:bh + img.shape[0], :img.shape[1]] = img
    pil = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(pil)
    for i, line in enumerate(lines):
        color = (255, 220, 80) if i == 0 else (230, 230, 230)
        draw.text((12, 8 + 28 * i), line, font=font, fill=color)
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR), bh


def _select(img, lines):
    shown, bh = with_banner(img, lines)
    cv2.namedWindow(WIN, cv2.WINDOW_AUTOSIZE)
    try:
        cv2.setWindowProperty(WIN, cv2.WND_PROP_TOPMOST, 1)
    except Exception:
        pass
    x, y, w, h = cv2.selectROI(WIN, shown, showCrosshair=False, fromCenter=False)
    if w < 3 or h < 3:
        return None
    y -= bh
    if y < 0:
        h += y
        y = 0
    x2, y2 = min(img.shape[1], x + w), min(img.shape[0], y + h)
    if x2 - x < 3 or y2 - y < 3:
        return None
    return x, y, x2 - x, y2 - y


def ask_box(frame, step, screen_w, screen_h):
    """Повертає [x, y, w, h] у пікселях екрана або None (пропущено)."""
    H, W = frame.shape[:2]
    scale = min(1.0, (screen_w * 0.92) / W, (screen_h * 0.80) / H)
    small = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    tail = "Тягни мишкою рамку, потім ENTER." + (
        "" if step["required"] else "  Пропустити — клавіша C.")
    while True:
        box = _select(small, step["lines"] + [tail])
        if box is None and step["required"]:
            print("  Цей пункт обов'язковий — обведи, будь ласка.")
            continue
        break
    if box is None:
        return None
    x, y, w, h = [int(round(v / scale)) for v in box]
    if not step["refine"]:
        return [x, y, w, h]
    # уточнення у збільшеному вигляді
    pad = max(40, w // 2, h)
    x0, y0 = max(0, x - pad), max(0, y - pad)
    x1, y1 = min(W, x + w + pad), min(H, y + h + pad)
    part = frame[y0:y1, x0:x1]
    zoom = min(6.0, (screen_w * 0.85) / part.shape[1], (screen_h * 0.7) / part.shape[0])
    zoom = max(zoom, 1.0)
    big = cv2.resize(part, None, fx=zoom, fy=zoom, interpolation=cv2.INTER_NEAREST)
    fine = _select(big, step["lines"] + [
        "ЗБІЛЬШЕНО: уточни рамку і натисни ENTER.  Залишити як було — клавіша C."])
    if fine is None:
        return [x, y, w, h]
    fx, fy, fw, fh = fine
    return [x0 + int(fx / zoom), y0 + int(fy / zoom),
            max(3, int(round(fw / zoom))), max(3, int(round(fh / zoom)))]


# ------------------------------------------------------------------ знімки

def capture_on_f9(screen, message):
    import time

    import keys

    print()
    print(message)
    print("  … чекаю на F9 (натискай прямо в грі)")
    hk = keys.Hotkeys(("F9",))
    while True:
        if "F9" in hk.poll():
            frame = screen.grab()
            keys.beep()
            if float(frame.mean()) < 4:
                print("  [!!] Знімок вийшов ЧОРНИМ — бот не бачить гру. У GTA постав")
                print("       «Вікно без рамки» (Налаштування → Графіка → Тип екрана) і натисни F9 ще раз.")
                continue
            print("  [OK] Знімок зроблено")
            return frame
        time.sleep(0.03)


# ------------------------------------------------------------------ запис і перевірка

def apply_steps(cfg, frame, boxes, base_dir):
    """boxes: {name: [x, y, w, h] | None} → записує в cfg і зберігає зразки кнопок."""
    tdir = Path(base_dir) / "templates"
    tdir.mkdir(exist_ok=True)
    for step in STEPS_BET + STEPS_TURN:
        name = step["name"]
        if name not in boxes:
            continue
        box = boxes[name]
        if step["kind"] == "template":
            if box is None:
                cfg["templates"][name] = None
                continue
            x, y, w, h = box
            rel = f"templates/{name}.png"
            cv2.imwrite(str(Path(base_dir) / rel), frame[y:y + h, x:x + w])
            cfg["templates"][name] = {"region": [x, y, w, h], "file": rel, "threshold": None}
        else:
            cfg["regions"][name] = box


def verify(cfg, frame_bet, frame_turn, ocr, base_dir):
    """Перевіряє калібрування на двох знімках; виставляє пороги. Повертає (усе_добре, рядки)."""
    ok = True
    lines = []
    pairs = {"bet": (frame_bet, frame_turn), "turn": (frame_turn, frame_bet),
             "double": (frame_turn, frame_bet)}
    names = {"bet": "«Зробити ставку»", "turn": "«Ще карту»", "double": "«Подвоїти»"}
    for name, (pos_frame, neg_frame) in pairs.items():
        info = cfg["templates"].get(name)
        if not info:
            continue
        det = vision.TemplateDetector.from_config(cfg, name, base_dir)
        pos, neg = det.score(pos_frame), det.score(neg_frame)
        thr = min(0.9, max(0.55, (pos + neg) / 2))
        info["threshold"] = round(thr, 3)
        good = pos - neg >= 0.2
        ok &= good
        lines.append(f"  {'[OK]' if good else '[!!]'} Кнопка {names[name]}: схожість {pos:.2f} там, де "
                     f"вона є, і {neg:.2f}, де її немає" +
                     ("" if good else " — ЗАМАЛО різниці, обведи щільніше саму кнопку з написом"))

    r = cfg["regions"]
    checks = [("player_total", frame_turn, vision.parse_hand_total, "«У вас»", True),
              ("dealer_total", frame_turn, vision.parse_dealer, "«Дилер»", True),
              ("bet_amount", frame_bet, vision.parse_money, "ставка", False),
              ("balance", frame_bet, vision.parse_money, "баланс", False)]
    values = {}
    for name, frame, parser, label, required in checks:
        if not r.get(name):
            continue
        reader = vision.ValueReader(ocr, r[name], parser)
        value = reader.read(frame)
        values[name] = value
        if value is None:
            ok &= not required
            lines.append(f"  [!!] {label}: не вдалося прочитати (бачу «{reader.last_text}»). "
                         "Обведи плашку ширше, разом з краями.")
        else:
            lines.append(f"  [OK] {label}: {vision_value(value, name)}   (розпізнано «{reader.last_text}»)")

    if values.get("player_total") and values.get("dealer_total"):
        t, d = values["player_total"], values["dealer_total"]
        if t <= 21 and 2 <= d <= 11:
            hard = decide(t, False, d, True)
            line = f"  → Для руки на знімку ({t} проти {'туза' if d == 11 else d}) бот зробить: "
            line += f"{ACTION_NAMES[hard]}"
            if t >= 12:
                soft = decide(t, True, d, True)
                if soft != hard:
                    line += f" (а якщо в руці туз — {ACTION_NAMES[soft]})"
            lines.append(line)
    return ok, lines


def vision_value(v, name):
    return f"{v:,}".replace(",", " ") if name in ("bet_amount", "balance") else str(v)


# ------------------------------------------------------------------ main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image-a", help="скріншот фази ставки (замість F9)")
    ap.add_argument("--image-b", help="скріншот твого ходу (замість F9)")
    args = ap.parse_args()

    cfg = C.load_config()
    exe = vision.find_tesseract(cfg.get("tesseract_cmd", ""))
    if not exe:
        print("Не знайдено Tesseract. Запусти 1_INSTALL.bat ще раз.")
        return 1
    ocr = vision.OCR(exe)

    print("=" * 70)
    print(" КАЛІБРУВАННЯ БОТА")
    print("=" * 70)
    print("Порада: у налаштуваннях GTA → Графіка → Тип екрана постав")
    print("«Вікно без рамки» (Windowed Borderless) — так бот точно бачить гру.")

    screen = None
    if args.image_a and args.image_b:
        frame_a, frame_b = cv2.imread(args.image_a), cv2.imread(args.image_b)
        sw, sh = frame_a.shape[1], frame_a.shape[0]
    else:
        screen = vision.Screen(cfg["monitor"])
        sw, sh = screen.size
        frame_a = capture_on_f9(screen, "КРОК 1. Сядь за стіл блекджеку. Коли внизу праворуч буде\n"
                                        "«Редагування ставки / Зробити ставку» — натисни F9.")
    print("\nЗараз відкриється вікно зі знімком. Якщо не видно — Alt+Tab.")
    boxes = {s["name"]: ask_box(frame_a, s, sw, sh) for s in STEPS_BET}
    apply_steps(cfg, frame_a, boxes, C.BASE_DIR)
    cv2.destroyAllWindows()

    if screen is not None:
        frame_b = capture_on_f9(screen, "КРОК 2. Повернись у гру, зроби ставку (Enter) і дочекайся свого\n"
                                        "ходу: внизу «Ще карту / Достатньо / Подвоїти». Тоді натисни F9.\n"
                                        "(Нічого не натискай у грі, поки не закінчиш обводити.)")
    boxes = {s["name"]: ask_box(frame_b, s, sw, sh) for s in STEPS_TURN}
    apply_steps(cfg, frame_b, boxes, C.BASE_DIR)
    cv2.destroyAllWindows()

    cfg["screen_size"] = [frame_a.shape[1], frame_a.shape[0]]
    cv2.imwrite(str(C.BASE_DIR / "templates" / "screen_bet.png"), frame_a)
    cv2.imwrite(str(C.BASE_DIR / "templates" / "screen_turn.png"), frame_b)

    ok, lines = verify(cfg, frame_a, frame_b, ocr, C.BASE_DIR)
    C.save_config(cfg)
    print()
    print("ПЕРЕВІРКА:")
    for line in lines:
        print(line)
    print()
    if ok:
        print("Усе гаразд, налаштування збережено. Перевір числа вище — вони мають збігатися")
        print("з тим, що на екрані. Далі: 3_HINTS_MODE.bat (перевірка) або 4_START_BOT.bat.")
    else:
        print("Є проблеми (позначені [!!]). Запусти 2_CALIBRATE.bat ще раз.")
    print("Якщо в грі ти потім змінив роздільну здатність — калібруй заново.")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
