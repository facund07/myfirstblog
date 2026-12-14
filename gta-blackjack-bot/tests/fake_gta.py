"""Імітація столу блекджеку з GTA для перевірки бота без гри.

Малює інтерфейс, схожий на справжній (плашки «У вас»/«Дилер», панелі кнопок,
карти), і реагує на клавіші так само, як гра. Записує кожне рішення бота,
щоб порівняти з правильною стратегією.
"""
import random
import time

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
FONT_B = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]


def card_value(rank):
    if rank == "A":
        return 11
    if rank in ("10", "J", "Q", "K"):
        return 10
    return int(rank)


def hand_value(cards):
    total = sum(card_value(c) for c in cards)
    aces = sum(1 for c in cards if c == "A")
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total, aces > 0  # (сума, м'яка)


class FakeGTA:
    W, H = 1280, 720

    def __init__(self, seed=0, show_first_card=True, dealer_ace_text="11", speed=1.0,
                 hide_bar_on_hit=0.5, ace_rate=0.18, start_balance=50000):
        self.rng = random.Random(seed)
        self.show_first_card = show_first_card
        self.dealer_ace_text = dealer_ace_text
        self.speed = speed
        self.hide_bar_on_hit = hide_bar_on_hit
        self.ace_rate = ace_rate
        self.balance = start_balance
        self.bet = 500
        self.f = ImageFont.truetype(FONT, 15)
        self.fb = ImageFont.truetype(FONT_B, 15)
        self.fcard = ImageFont.truetype(FONT_B, 22)
        nrng = np.random.default_rng(seed)
        gx = np.linspace(0, 1, self.W)[None, :, None]
        gy = np.linspace(0, 1, self.H)[:, None, None]
        base = np.array([90, 140, 20], np.float32) * (1 - gx) + np.array([60, 90, 25], np.float32) * gx
        base = base + gy * 40 + nrng.normal(0, 6, (self.H, self.W, 3))
        self.bg = np.clip(base, 0, 255).astype(np.uint8)
        self.layout = {}
        self.decisions = []    # (cards, dealer_up, can_double, key, expected_key)
        self.mistakes = []
        self.hands_done = 0
        self.ignored_keys = []
        self._enter_betting()

    # ------------------------------------------------ час і стан

    def now(self):
        return time.monotonic()

    def _enter_betting(self):
        self.phase = "betting"
        self.player = []
        self.dealer = []
        self.dealer_hidden = True
        self.total_bet = 0
        self.decided = 0
        self.events = []

    def _draw(self):
        if self.rng.random() < self.ace_rate:
            return "A"
        return self.rng.choice(RANKS[1:])

    def _schedule(self, delay, fn):
        self.events.append((self.now() + delay / self.speed, fn))

    def update(self):
        now = self.now()
        due = [e for e in self.events if e[0] <= now]
        self.events = [e for e in self.events if e[0] > now]
        for _, fn in sorted(due, key=lambda e: e[0]):
            fn()

    def _start_turn(self):
        total, _ = hand_value(self.player)
        if total >= 21:
            self._dealer_play()
        else:
            self.phase = "turn"

    def _dealer_play(self):
        self.phase = "dealer"
        self.dealer_hidden = False

        def finish():
            p, _ = hand_value(self.player)
            while hand_value(self.dealer)[0] < 17:
                self.dealer.append(self._draw())
            d, _ = hand_value(self.dealer)
            if p > 21:
                pass
            elif p == 21 and len(self.player) == 2 and not (d == 21 and len(self.dealer) == 2):
                self.balance += int(self.total_bet * 2.5)
            elif d > 21 or p > d:
                self.balance += self.total_bet * 2
            elif p == d:
                self.balance += self.total_bet
            self.phase = "result"
            self.hands_done += 1
            self._schedule(0.5, self._enter_betting)

        self._schedule(0.4, finish)

    # ------------------------------------------------ клавіші

    def key(self, name):
        self.update()
        if self.phase == "betting":
            if name == "enter" and self.balance >= self.bet:
                self.balance -= self.bet
                self.total_bet = self.bet
                self.phase = "dealing"
                self._schedule(0.20, lambda: self.dealer.append(self._draw()))   # закрита
                self._schedule(0.45, lambda: self.player.append(self._draw()))
                self._schedule(0.70, lambda: self.dealer.append(self._draw()))   # відкрита
                self._schedule(0.95, lambda: self.player.append(self._draw()))
                self._schedule(1.15, self._start_turn)
            elif name == "right":
                self.bet = min(50000, self.bet + 500)
            elif name == "left":
                self.bet = max(500, self.bet - 500)
            else:
                self.ignored_keys.append((self.phase, name))
            return
        if self.phase != "turn":
            self.ignored_keys.append((self.phase, name))
            return
        can_double = len(self.player) == 2 and self.decided == 0
        total, soft = hand_value(self.player)
        from strategy import decide  # правильна відповідь з повною інформацією
        expected = {"hit": "enter", "stand": "space", "double": "tab"}[
            decide(total, soft, card_value(self.dealer[1]), can_double)]
        if name in ("enter", "space", "tab"):
            self.decisions.append((list(self.player), self.dealer[1], can_double, name, expected))
            if name != expected:
                self.mistakes.append(self.decisions[-1])
        if name == "enter":
            self.decided += 1
            self.player.append(self._draw())
            if self.rng.random() < self.hide_bar_on_hit:
                self.phase = "anim"
                self._schedule(0.35, self._start_turn)
            elif hand_value(self.player)[0] >= 21:
                self._dealer_play()
        elif name == "space":
            self.decided += 1
            self._dealer_play()
        elif name == "tab":
            if not can_double:
                self.ignored_keys.append((self.phase, name))
                return
            self.decided += 1
            self.balance -= self.bet
            self.total_bet += self.bet
            self.player.append(self._draw())
            self.phase = "anim"
            self._schedule(0.35, self._dealer_play)
        else:
            self.ignored_keys.append((self.phase, name))

    # ------------------------------------------------ малювання

    def _pill(self, d, x, y, text, light):
        w = int(self.f.getlength(text)) + 24
        h = 28
        d.rounded_rectangle([x, y, x + w, y + h], radius=14,
                            fill=(232, 230, 225, 235) if light else (40, 40, 46, 225))
        d.text((x + 12, y + 6), text, font=self.f, fill=(110, 110, 110) if light else (245, 245, 245))
        return [x, y, w, h]

    def _bar(self, d, items, right, y):
        """Панель кнопок, вирівняна праворуч; повертає рамки кожної кнопки."""
        widths = [int(self.fb.getlength(k)) + 10 + int(self.f.getlength(t)) + 28 for k, t in items]
        total = sum(widths)
        x = right - total
        d.rounded_rectangle([x - 8, y - 6, right + 8, y + 30], radius=8, fill=(25, 28, 34, 215))
        boxes = []
        for (k, t), w in zip(items, widths):
            kw = int(self.fb.getlength(k)) + 8
            d.rounded_rectangle([x, y, x + kw, y + 22], radius=4, fill=(70, 74, 82, 255))
            d.text((x + 4, y + 3), k, font=self.fb, fill=(240, 240, 240))
            d.text((x + kw + 6, y + 3), t, font=self.f, fill=(240, 240, 240))
            boxes.append([x - 2, y - 2, w - 18, 26])
            x += w
        return boxes

    def _card(self, d, x, y, rank, hidden=False):
        if hidden:
            d.rounded_rectangle([x, y, x + 64, y + 92], radius=6, fill=(150, 60, 60), outline=(255, 255, 255))
            return
        d.rounded_rectangle([x, y, x + 64, y + 92], radius=6, fill=(250, 250, 250), outline=(120, 120, 120))
        d.text((x + 5, y + 3), rank, font=self.fcard, fill=(20, 20, 20))

    def render(self):
        self.update()
        frame = self.bg.copy()
        # «живий» фон: трохи шуму, як у 3D-грі
        noise = np.random.default_rng().integers(-3, 4, frame.shape, dtype=np.int16)
        frame = np.clip(frame.astype(np.int16) + noise, 0, 255).astype(np.uint8)
        img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).convert("RGBA")
        ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        L = self.layout

        # карти дилера
        for i, r in enumerate(self.dealer):
            self._card(d, 560 + i * 72, 150, r, hidden=(i == 0 and self.dealer_hidden))
        # мої карти (кожна наступна трохи вище й правіше)
        for i, r in enumerate(self.player):
            self._card(d, 600 + i * 26, 520 - i * 16, r)
        L["player_cards"] = [590, 430, 200, 190]

        # плашки
        x = 540
        if self.player and (self.show_first_card or len(self.player) >= 2):
            total, _ = hand_value(self.player)
            box = self._pill(d, x, 650, f"У вас: {total}", True)
            x += box[2] + 8
        else:
            x += 92
        if len(self.dealer) >= 2:
            up = self.dealer[1]
            txt = self.dealer_ace_text if up == "A" else str(card_value(up))
            if not self.dealer_hidden:
                txt = str(hand_value(self.dealer)[0])
            L["dealer_pill"] = self._pill(d, x, 650, f"Дилер: {txt}", False)

        # баланс і ставка
        d.ellipse([20, 682, 34, 696], outline=(80, 200, 230), width=3)   # значок фішки
        d.text((42, 680), f"{self.balance:,}".replace(",", " "), font=self.fb, fill=(240, 240, 240))
        L["balance"] = [38, 674, 120, 30]
        d.rounded_rectangle([880, 572, 1080, 604], radius=8, fill=(25, 28, 34, 215))
        d.text((892, 580), "Ви ставите:", font=self.f, fill=(160, 160, 160))
        d.text((985, 580), f"{self.bet:,}".replace(",", " "), font=self.fb, fill=(240, 240, 240))
        L["bet_amount"] = [978, 574, 98, 28]
        d.rounded_rectangle([1090, 572, 1260, 604], radius=8, fill=(25, 28, 34, 215))
        d.text((1100, 580), f"Загальна ставка: {self.total_bet}", font=self.f, fill=(160, 160, 160))

        if self.phase == "betting":
            boxes = self._bar(d, [("<- ->", "Редагування ставки"), ("Enter", "Зробити ставку"),
                                  ("ESC", "Вийти з гри")], 1250, 622)
            L["bet_button"] = boxes[1]
        elif self.phase == "turn":
            items = [("Enter", "Ще карту"), ("Space", "Достатньо")]
            can_double = len(self.player) == 2 and self.decided == 0
            if can_double:
                items.append(("Tab", "Подвоїти"))
            items.append(("Shift", "Спліт"))
            boxes = self._bar(d, items, 1250, 622)
            L["turn_button"] = boxes[0]
            if can_double:
                L["double_button"] = boxes[2]
        img = Image.alpha_composite(img, ov).convert("RGB")
        return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)


class FakeScreen:
    def __init__(self, game):
        self.game = game
        self.size = (game.W, game.H)

    def grab(self):
        return self.game.render()


class FakeKeyboard:
    def __init__(self, game):
        self.game = game
        self.log = []

    def press(self, name):
        self.log.append(name)
        self.game.key(name)


class NoHotkeys:
    def poll(self):
        return []
