"""Бот для блекджеку в GTA 5.

  python bot.py           — грає сам (F8 старт/пауза, F9 скріншот, F10 вихід)
  python bot.py --hints   — лише підказує в консолі, нічого не натискає
"""
import argparse
import datetime
import random
import sys
import time
from pathlib import Path

import cv2

import config as C
import vision
from strategy import ACTION_NAMES, DOUBLE, HIT, STAND, decide
from tracker import PHASE_BETTING, PHASE_DEALING, HandTracker


class Logger:
    def __init__(self, path=None, echo=True):
        self.path = path
        self.echo = echo

    def __call__(self, msg):
        line = f"[{datetime.datetime.now():%H:%M:%S}] {msg}"
        if self.echo:
            print(line, flush=True)
        if self.path:
            try:
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(line + "\n")
            except OSError:
                pass


def fmt_money(v):
    return "?" if v is None else f"{v:,}".replace(",", " ")


def dealer_name(v):
    return "туза" if v == 11 else str(v)


class Bot:
    def __init__(self, cfg, screen, keyboard, hotkeys, ocr, *, hints=False, log=None,
                 focus_title=None, base_dir=C.BASE_DIR, start_running=False,
                 quit_when_stopped=False, clock=time.monotonic, sleeper=time.sleep):
        self.cfg = cfg
        self.screen = screen
        self.keyboard = keyboard
        self.hotkeys = hotkeys
        self.hints = hints
        self.log = log or Logger()
        self.focus_title = focus_title
        self.base_dir = Path(base_dir)
        self.clock = clock
        self.sleeper = sleeper
        self.quit_when_stopped = quit_when_stopped

        t = cfg["templates"]
        if not t.get("bet") or not t.get("turn"):
            raise RuntimeError("Бот ще не відкалібрований — спершу запусти 2_CALIBRATE.bat")
        r = cfg["regions"]
        if not r.get("player_total") or not r.get("dealer_total"):
            raise RuntimeError("Бот ще не відкалібрований — спершу запусти 2_CALIBRATE.bat")

        self.det_bet = vision.TemplateDetector.from_config(cfg, "bet", self.base_dir)
        self.det_turn = vision.TemplateDetector.from_config(cfg, "turn", self.base_dir)
        self.det_double = vision.TemplateDetector.from_config(cfg, "double", self.base_dir)
        self.player = vision.ValueReader(ocr, r["player_total"], vision.parse_hand_total)
        self.dealer = vision.ValueReader(ocr, r["dealer_total"], vision.parse_dealer)
        self.balance_reader = vision.ValueReader(ocr, r.get("balance"), vision.parse_money)
        self.bet_reader = vision.ValueReader(ocr, r.get("bet_amount"), vision.parse_money)
        self.cards_region = r.get("player_cards")

        self.tracker = HandTracker()
        self.running = start_running or hints
        self.quit = False
        self.stats = {HIT: 0, STAND: 0, DOUBLE: 0}
        self.hands_bet = 0
        self.start_balance = None
        self.last_balance = None
        self.bet_placed_at = None
        self.bet_adjusted = False
        self.last_known_screen = clock()
        self.unknown_reported = False
        self.read_failures = 0
        self.no_reaction = 0
        self.last_hint = None
        self._focus_warned = 0.0

    # ------------------------------------------------------------ службове

    def check_hotkeys(self):
        for key in self.hotkeys.poll():
            if key == "F8":
                self.running = not self.running
                self.log(">>> Бот ПРАЦЮЄ" if self.running else "||  Бот на ПАУЗІ (F8 — продовжити)")
                if self.running:
                    self.last_known_screen = self.clock()
            elif key == "F9":
                self.save_screenshot("shot")
            elif key == "F10":
                self.log("Вихід (F10)")
                self.quit = True

    def wait(self, seconds):
        """Пауза, під час якої працюють гарячі клавіші. False — якщо бота зупинили."""
        end = self.clock() + seconds
        while True:
            self.check_hotkeys()
            if self.quit or not self.running:
                return False
            left = end - self.clock()
            if left <= 0:
                return True
            self.sleeper(min(0.03, left))

    def stop(self, reason):
        self.log(f"[СТОП] {reason}")
        self.running = False
        if self.quit_when_stopped:
            self.quit = True

    def save_screenshot(self, prefix, frame=None):
        try:
            if frame is None:
                frame = self.screen.grab()
            folder = self.base_dir / "screenshots"
            folder.mkdir(exist_ok=True)
            path = folder / f"{prefix}_{datetime.datetime.now():%Y%m%d_%H%M%S}.png"
            cv2.imwrite(str(path), frame)
            self.log(f"Скріншот збережено: {path}")
        except Exception as e:  # скріншот не має ламати гру
            self.log(f"Не вдалося зберегти скріншот: {e}")

    def focus_ok(self):
        if self.focus_title is None:
            return True
        title = self.focus_title()
        want = self.cfg["game_window_title"].lower()
        if want and want not in title.lower():
            if self.clock() - self._focus_warned > 10:
                self.log(f"GTA не активна (зараз активне вікно «{title}») — нічого не натискаю")
                self._focus_warned = self.clock()
            return False
        return True

    def press(self, action_key):
        key = self.cfg["keys"][action_key]
        try:
            self.keyboard.press(key)
        except OSError as e:
            self.stop(str(e))
            return False
        return True

    def human_pause(self):
        return self.wait(random.uniform(*self.cfg["delay_before_action"]))

    # ------------------------------------------------------------ головний цикл

    def run(self):
        if self.hints:
            self.log("Режим ПІДКАЗОК: бот нічого не натискає, лише пише, як правильно ходити.")
        else:
            self.log("Бот готовий. Перейди в GTA, сядь за стіл і натисни F8, щоб почати.")
        self.log("F8 — старт/пауза · F9 — скріншот · F10 — вихід")
        while not self.quit:
            self.check_hotkeys()
            if self.quit:
                break
            if not self.running:
                self.sleeper(0.05)
                continue
            self.step(self.screen.grab())
        self.print_stats()

    def step(self, frame):
        now = self.clock()
        if self.det_bet.visible(frame):
            self.last_known_screen = now
            self.unknown_reported = False
            self.on_bet(frame)
            self.wait(self.cfg["tick"])
            return
        if self.det_turn.visible(frame):
            self.last_known_screen = now
            self.unknown_reported = False
            self.on_turn(frame)
            return
        # роздача, анімація або результат
        self.tracker.start_dealing()
        if self.tracker.phase == PHASE_DEALING:
            self.tracker.observe_deal_total(self.player.read(frame))
        if (now - self.last_known_screen > self.cfg["unknown_screen_after"]
                and not self.unknown_reported):
            if float(frame.mean()) < 4:
                self.log("Бачу лише ЧОРНИЙ екран. У GTA постав «Вікно без рамки» "
                         "(Налаштування → Графіка → Тип екрана).")
            self.log("Давно не бачу ні ставки, ні свого ходу. Ти за столом? "
                     "Зберігаю скріншот, щоб розібратися.")
            self.save_screenshot("unknown", frame)
            self.unknown_reported = True
        self.wait(self.cfg["tick"])

    # ------------------------------------------------------------ ставка

    def on_bet(self, frame):
        if self.tracker.start_betting():
            self.bet_placed_at = None
            self.bet_adjusted = False
            self.on_new_round(frame)
        if self.hints or not self.cfg["auto_bet"]:
            return
        now = self.clock()
        if self.bet_placed_at is not None:
            if now - self.bet_placed_at < self.cfg["bet_retry_after"]:
                return
            self.log("Ставка, схоже, не прийнялась — натискаю ще раз")
        if self.bet_placed_at is None:
            if self.cfg["max_hands"] and self.hands_bet >= self.cfg["max_hands"]:
                self.stop(f"Зіграно {self.hands_bet} роздач — як і просив, зупиняюсь")
                return
            bal = self.last_balance
            low, high = self.cfg["stop_if_balance_below"], self.cfg["stop_if_balance_above"]
            if bal is not None and low and bal < low:
                self.stop(f"Баланс {fmt_money(bal)} нижче {fmt_money(low)} — зупиняюсь")
                return
            if bal is not None and high and bal >= high:
                self.stop(f"Баланс {fmt_money(bal)} досяг {fmt_money(high)} — зупиняюсь")
                return
        if self.cfg["target_bet"] and not self.bet_adjusted:
            self.bet_adjusted = True
            if not self.adjust_bet():
                return
        if not self.human_pause() or not self.focus_ok():
            return
        if not self.det_bet.visible(self.screen.grab()):
            return
        if self.press("place_bet"):
            if self.bet_placed_at is None:
                self.hands_bet += 1
            self.bet_placed_at = self.clock()

    def read_money_twice(self, reader, frame):
        """Число, прочитане однаково на двох знімках (захист від хибного читання)."""
        first = reader.read(frame)
        if first is None:
            return None
        self.sleeper(0.15)
        return first if reader.read(self.screen.grab()) == first else None

    def on_new_round(self, frame):
        bal = self.read_money_twice(self.balance_reader, frame)
        msg = f"── Роздача #{self.tracker.hand_no}"
        if bal is not None:
            if self.start_balance is None:
                self.start_balance = bal
            if self.last_balance is not None and bal != self.last_balance:
                diff = bal - self.last_balance
                msg += f" · минула рука: {'+' if diff > 0 else ''}{fmt_money(diff)}"
            total = bal - self.start_balance
            msg += f" · баланс {fmt_money(bal)} ({'+' if total > 0 else ''}{fmt_money(total)} за сесію)"
            self.last_balance = bal
        self.log(msg)

    def adjust_bet(self):
        target = self.cfg["target_bet"]
        amount = self.bet_reader.read(self.screen.grab())
        if amount is None:
            self.log("Не можу прочитати суму ставки — лишаю як є")
            return True
        went_up = False
        for _ in range(80):
            if amount == target or (went_up and amount > target):
                break
            if amount < target:
                key, went_up = "bet_up", True
            else:
                key = "bet_down"
            if not self.focus_ok() or not self.wait(random.uniform(0.12, 0.25)):
                return False
            if not self.press(key):
                return False
            if not self.wait(0.3):
                return False
            new = self.bet_reader.read(self.screen.grab())
            if new is None or new == amount:
                self.log("Ставка більше не змінюється (досягнуто межу?)")
                break
            amount = new
        if amount > target:  # перестрибнули — на крок назад
            if self.press("bet_down"):
                self.wait(0.3)
                amount = self.bet_reader.read(self.screen.grab()) or amount
        self.log(f"Ставка: {fmt_money(amount)}")
        return True

    # ------------------------------------------------------------ мій хід

    def read_stable(self, frame):
        t1, d1 = self.player.read(frame), self.dealer.read(frame)
        if t1 is None or d1 is None:
            return None
        if not self.wait(self.cfg["stable_delay"]):
            return None
        frame2 = self.screen.grab()
        if not self.det_turn.visible(frame2):
            return None
        t2, d2 = self.player.read(frame2), self.dealer.read(frame2)
        if (t1, d1) != (t2, d2):
            return None
        return t1, d1, frame2

    def can_double(self, frame):
        if self.tracker.double_blocked:
            return False
        if self.det_double is not None:
            return self.det_double.visible(frame)
        return self.tracker.can_double_guess()

    def on_turn(self, frame):
        if self.tracker.turn_started_unexpectedly():
            self.log(f"── Роздача #{self.tracker.hand_no} (початок роздачі пропущено)")
        reading = self.read_stable(frame)
        if reading is None:
            self.read_failures += 1
            if self.read_failures == 15:
                self.log("Не можу прочитати «У вас» / «Дилер». Зберігаю скріншот. "
                         f"Читаю: «{self.player.last_text}» / «{self.dealer.last_text}»")
                self.save_screenshot("unreadable", frame)
            self.wait(0.15)
            return
        self.read_failures = 0
        total, dealer, frame = reading
        state = self.tracker.state_for(total)
        can_double = self.can_double(frame)
        action = decide(total, state.soft, dealer, can_double, self.cfg["dealer_hits_soft_17"])

        if state.soft:
            kind = "м'яка"
        else:
            kind = "тверда" if state.certain else "тверда?"
        if state.note:
            kind += f": {state.note}"
        key = self.cfg["keys"][action]
        line = (f"Роздача #{self.tracker.hand_no}: у тебе {total} ({kind}), у дилера "
                f"{dealer_name(dealer)} → {ACTION_NAMES[action]} [{key.upper()}]")
        signature = (self.tracker.hand_no, self.tracker.decisions, total, dealer, action)
        if signature != self.last_hint:
            self.log(line)
            self.last_hint = signature

        cards_before = vision.crop(frame, self.cards_region).copy() if self.cards_region else None
        if not self.hints:
            if not self.human_pause() or not self.focus_ok():
                return
            check = self.screen.grab()
            if not self.det_turn.visible(check) or self.player.read(check) != total:
                return  # поки чекали, щось змінилось — подивимось ще раз
            if not self.press(action):
                return
        timeout = 120 if self.hints else self.cfg["action_timeout"]
        result = self.wait_for_change(total, cards_before, timeout)
        if result == "paused":
            return
        if result == "timeout":
            if self.hints:
                return
            if action == DOUBLE:
                self.tracker.double_blocked = True
                self.log("Подвоїти зараз не можна — граю без подвоєння")
                return
            self.no_reaction += 1
            if self.no_reaction >= 4:
                self.stop("Гра не реагує на натискання. Перевір, що GTA активна, і натисни F8")
                self.no_reaction = 0
            else:
                self.log("Гра не відреагувала — пробую ще раз")
            return
        self.no_reaction = 0
        self.stats[action] += 1
        if self.hints:
            # невідомо, що натиснув гравець: якщо хід триває — значить, брав карту
            self.tracker.action_registered(card_expected=True)
        elif action in (STAND, DOUBLE):
            self.tracker.action_registered(card_expected=(action == DOUBLE))
            self.tracker.hand_finished()
            self.wait_turn_gone()
            return
        else:
            self.tracker.action_registered(card_expected=True)
        if result in ("total", "cards"):
            self.wait_settle()

    def wait_for_change(self, total, cards_before, timeout):
        end = self.clock() + timeout
        candidate = None
        while self.clock() < end:
            if not self.wait(0.08):
                return "paused"
            frame = self.screen.grab()
            if not self.det_turn.visible(frame):
                return "turn_gone"
            if cards_before is not None:
                now_cards = vision.crop(frame, self.cards_region)
                if vision.region_diff(cards_before, now_cards) > self.cfg["cards_change_threshold"]:
                    return "cards"
            value = self.player.read(frame)
            if value is not None and value != total:
                if value == candidate:  # нова сума прочитана двічі поспіль
                    return "total"
                candidate = value
            else:
                candidate = None
        return "timeout"

    def wait_turn_gone(self, seconds=3.0):
        """Після «Достатньо»/«Подвоїти» чекаємо, поки зникнуть кнопки ходу."""
        end = self.clock() + seconds
        while self.clock() < end:
            if not self.det_turn.visible(self.screen.grab()):
                return
            if not self.wait(0.08):
                return

    def wait_settle(self):
        """Чекаємо, поки карта «долетить» і картинка заспокоїться."""
        if not self.cards_region:
            self.wait(0.8)
            return
        prev = vision.crop(self.screen.grab(), self.cards_region).copy()
        calm = 0
        end = self.clock() + 3.0
        while self.clock() < end and calm < 3:
            if not self.wait(0.1):
                return
            cur = vision.crop(self.screen.grab(), self.cards_region).copy()
            calm = calm + 1 if vision.region_diff(prev, cur) < self.cfg["cards_settle_threshold"] else 0
            prev = cur

    def print_stats(self):
        s = self.stats
        msg = (f"Підсумок: роздач {self.tracker.hand_no}, рішень: взяти {s[HIT]}, "
               f"стоп {s[STAND]}, подвоїти {s[DOUBLE]}")
        if self.start_balance is not None and self.last_balance is not None:
            diff = self.last_balance - self.start_balance
            msg += f" · результат {'+' if diff > 0 else ''}{fmt_money(diff)}"
        self.log(msg)


def main():
    ap = argparse.ArgumentParser(description="Бот для блекджеку в GTA 5")
    ap.add_argument("--hints", action="store_true", help="лише підказки, без натискань")
    args = ap.parse_args()

    import keys

    log = Logger(C.LOG_PATH)
    cfg = C.load_config()
    exe = vision.find_tesseract(cfg.get("tesseract_cmd", ""))
    if not exe:
        log("Не знайдено Tesseract (розпізнавання тексту). Запусти 1_INSTALL.bat ще раз.")
        return 1
    screen = vision.Screen(cfg["monitor"])
    if cfg.get("screen_size") and list(screen.size) != list(cfg["screen_size"]):
        log(f"Увага: екран зараз {screen.size[0]}x{screen.size[1]}, а калібрували на "
            f"{cfg['screen_size'][0]}x{cfg['screen_size'][1]}. Перезапусти 2_CALIBRATE.bat.")
    keyboard = None if args.hints else keys.Keyboard(tuple(cfg["key_hold"]))
    try:
        bot = Bot(cfg, screen, keyboard, keys.Hotkeys(), vision.OCR(exe), hints=args.hints,
                  log=log, focus_title=keys.foreground_title if not args.hints else None)
    except (RuntimeError, FileNotFoundError) as e:
        log(str(e))
        return 1
    try:
        bot.run()
    except KeyboardInterrupt:
        bot.print_stats()
    return 0


if __name__ == "__main__":
    sys.exit(main())
