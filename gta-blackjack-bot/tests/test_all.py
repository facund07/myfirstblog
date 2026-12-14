"""Тести: стратегія, розбір чисел, відстеження туза і повна гра на імітації столу.

Запуск (з папки бота):  python -m unittest discover -s tests -v
"""
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import config as C  # noqa: E402
import vision  # noqa: E402
from strategy import DOUBLE, HIT, STAND, decide  # noqa: E402
from tracker import HandTracker  # noqa: E402

H, S, D = HIT, STAND, DOUBLE

# Еталонна таблиця базової стратегії: кілька колод, дилер стоїть на м'яких 17,
# подвоєння на будь-яких двох картах, без спліту/здачі. Стовпці: дилер 2..10, туз.
HARD = {
    8:  "H H H H H H H H H H",
    9:  "H D D D D H H H H H",
    10: "D D D D D D D D H H",
    11: "D D D D D D D D D H",
    12: "H H S S S H H H H H",
    13: "S S S S S H H H H H",
    14: "S S S S S H H H H H",
    15: "S S S S S H H H H H",
    16: "S S S S S H H H H H",
    17: "S S S S S S S S S S",
}
SOFT = {  # Ds = подвоїти, а якщо не можна — стоп
    13: "H H H D D H H H H H",
    14: "H H H D D H H H H H",
    15: "H H D D D H H H H H",
    16: "H H D D D H H H H H",
    17: "H D D D D H H H H H",
    18: "S Ds Ds Ds Ds S S H H H",
    19: "S S S S S S S S S S",
    20: "S S S S S S S S S S",
}
CODE = {"H": HIT, "S": STAND, "D": DOUBLE}


class StrategyTest(unittest.TestCase):
    def check(self, table, soft):
        for total, row in table.items():
            for dealer, cell in zip(range(2, 12), row.split()):
                with_double = DOUBLE if cell.startswith("D") else CODE[cell]
                without = STAND if cell == "Ds" else (HIT if cell == "D" else CODE[cell])
                self.assertEqual(decide(total, soft, dealer, True), with_double,
                                 f"{'soft' if soft else 'hard'} {total} vs {dealer}")
                self.assertEqual(decide(total, soft, dealer, False), without,
                                 f"{'soft' if soft else 'hard'} {total} vs {dealer} (без подвоєння)")

    def test_hard(self):
        self.check(HARD, False)

    def test_soft(self):
        self.check(SOFT, True)

    def test_edges(self):
        self.assertEqual(decide(5, False, 6, True), HIT)
        self.assertEqual(decide(12, True, 6, True), HIT)    # туз+туз без спліту
        self.assertEqual(decide(21, True, 10, True), STAND)
        self.assertEqual(decide(18, False, 11, True), STAND)


class ParseTest(unittest.TestCase):
    def test_player(self):
        p = vision.parse_hand_total
        self.assertEqual(p("Y Bac: 18", True), 18)
        self.assertEqual(p("y sac: 7", True), 7)
        self.assertEqual(p("Y Bac: 8/18", True), 18)
        self.assertEqual(p("Y Bac: 2 Au", True), 2)    # кусок сусідньої плашки
        self.assertIsNone(p("Ysac: 2il", True))
        self.assertIsNone(p("Ysac: 2il"))               # нестрогий режим теж не вигадує
        self.assertEqual(p("Y Bac: 1 8", True), 18)
        self.assertEqual(p("( Y Bac: 12)", True), 12)
        self.assertIsNone(p("( Y Bac: 103", True))
        self.assertIsNone(p("", True))

    def test_dealer(self):
        p = vision.parse_dealer
        self.assertEqual(p("Aunep: 5", True), 5)
        self.assertEqual(p("Aunep: 10", True), 10)
        self.assertEqual(p("Aunep: 11", True), 11)
        self.assertEqual(p("Aunep: A", True), 11)
        self.assertEqual(p("Aunep: 1/11", True), 11)
        self.assertIsNone(p("Aunep", True))
        self.assertIsNone(p("Aunep: 15", True))

    def test_money(self):
        self.assertEqual(vision.parse_money("© 5 000", True), 5000)
        self.assertEqual(vision.parse_money("1 250 000", True), 1250000)
        self.assertEqual(vision.parse_money("500", True), 500)


class TrackerTest(unittest.TestCase):
    def deal(self, totals, final):
        t = HandTracker()
        t.start_betting()
        t.start_dealing()
        for v in totals:
            t.observe_deal_total(v)
            t.observe_deal_total(v)  # стабільно (двічі)
        return t, t.state_for(final)

    def test_ace_first(self):
        _, s = self.deal([11], 18)
        self.assertTrue(s.soft and s.certain)

    def test_ace_second(self):
        _, s = self.deal([7], 18)
        self.assertTrue(s.soft and s.certain)

    def test_hard(self):
        _, s = self.deal([10], 18)
        self.assertTrue(not s.soft and s.certain)

    def test_aces_pair(self):
        _, s = self.deal([11], 12)
        self.assertTrue(s.soft)

    def test_unknown(self):
        _, s = self.deal([], 18)
        self.assertFalse(s.soft)
        self.assertFalse(s.certain)

    def test_after_hits(self):
        t, s = self.deal([2], 13)        # 2 + туз = м'яка 13
        self.assertTrue(s.soft)
        t.action_registered()
        s = t.state_for(13)              # +10: м'яка 13 → тверда 13 (сума та сама!)
        self.assertFalse(s.soft)
        t.action_registered()
        s = t.state_for(16)
        self.assertFalse(s.soft)
        t2, s = self.deal([5], 9)        # 5 + 4 = тверда 9
        t2.action_registered()
        s = t2.state_for(20)             # + туз = м'яка 20
        self.assertTrue(s.soft)
        t2.action_registered()
        s = t2.state_for(13)             # + 3 → 23 → тверда 13
        self.assertFalse(s.soft)

    def test_soft_stays_soft(self):
        t, s = self.deal([11], 14)       # туз + 3
        t.action_registered()
        s = t.state_for(17)              # + 3 → м'яка 17
        self.assertTrue(s.soft)


class OcrTest(unittest.TestCase):
    """Читання плашок, намальованих схожим на GTA шрифтом."""

    @classmethod
    def setUpClass(cls):
        exe = vision.find_tesseract()
        if not exe:
            raise unittest.SkipTest("tesseract не встановлено")
        cls.ocr = vision.OCR(exe)

    def test_pills(self):
        from fake_gta import FakeGTA

        g = FakeGTA(seed=3)
        g.key("enter")
        time.sleep(1.3)
        frame = g.render()
        self.assertEqual(g.phase, "turn")
        x, y, w, h = g.layout["dealer_pill"]
        dealer = vision.ValueReader(self.ocr, [x - 6, y - 6, w + 12, h + 12], vision.parse_dealer)
        from fake_gta import card_value, hand_value
        self.assertEqual(dealer.read(frame), card_value(g.dealer[1]))
        player = vision.ValueReader(self.ocr, [534, 644, 110, 40], vision.parse_hand_total)
        self.assertEqual(player.read(frame), hand_value(g.player)[0])


def calibrate_fake(game, base_dir, use_double=True, use_cards=True):
    """Калібрування на імітації — ті самі функції, що й справжній calibrate.py."""
    import calibrate

    cfg = C.load_config(Path(base_dir) / "nope.json")
    frame_a = game.render()
    assert game.phase == "betting"
    L = game.layout
    calibrate.apply_steps(cfg, frame_a, {
        "bet": L["bet_button"], "bet_amount": L["bet_amount"], "balance": L["balance"]}, base_dir)
    game.key("enter")
    deadline = time.monotonic() + 5
    while game.phase != "turn" or len(game.player) != 2:
        if time.monotonic() > deadline:   # випала двадцять одна — пробуємо ще раз
            return None
        time.sleep(0.05)
        game.update()
    frame_b = game.render()
    dx, dy, dw, dh = L["dealer_pill"]
    calibrate.apply_steps(cfg, frame_b, {
        "turn": L["turn_button"],
        "double": L["double_button"] if use_double else None,
        "player_total": [530, 642, 118, 44],
        "dealer_total": [dx - 14, dy - 8, dw + 40, dh + 16],
        "player_cards": L["player_cards"] if use_cards else None,
    }, base_dir)
    ocr = vision.OCR(vision.find_tesseract())
    ok, lines = calibrate.verify(cfg, frame_a, frame_b, ocr, base_dir)
    return cfg, ok, lines


class FullGameTest(unittest.TestCase):
    """Бот грає десятки роздач на імітації; кожне рішення звіряємо з правильним."""

    @classmethod
    def setUpClass(cls):
        if not vision.find_tesseract():
            raise unittest.SkipTest("tesseract не встановлено")

    def play(self, hands=30, seed=1, hints=False, **game_kw):
        from bot import Bot, Logger
        from fake_gta import FakeGTA, FakeKeyboard, FakeScreen, NoHotkeys

        tmp = tempfile.mkdtemp()
        cfg = None
        for attempt in range(5):
            game = FakeGTA(seed=seed + attempt * 100, **game_kw)
            res = calibrate_fake(game, tmp)
            if res:
                cfg, ok, lines = res
                break
        self.assertIsNotNone(cfg)
        self.assertTrue(ok, "\n".join(lines))
        # калібрування «з'їло» одну роздачу — доводимо її до кінця вручну
        game.key("space")
        game.decisions.clear()   # це натиснув тест, а не бот
        game.mistakes.clear()
        cfg.update({"delay_before_action": [0.02, 0.06], "max_hands": hands, "target_bet": 1500,
                    "stable_delay": 0.15, "tick": 0.05, "action_timeout": 2.0})
        log_lines = []
        bot = Bot(cfg, FakeScreen(game), FakeKeyboard(game), NoHotkeys(),
                  vision.OCR(vision.find_tesseract()), hints=hints, base_dir=tmp,
                  log=lambda m: log_lines.append(m), start_running=True, quit_when_stopped=True)
        start = time.monotonic()
        bot.run()
        return game, bot, log_lines, time.monotonic() - start

    def report(self, game, log_lines):
        bad = "\n".join(f"  карти {c}, дилер {up}, подвоїти={dbl}: натиснуто {k}, треба {e}"
                        for c, up, dbl, k, e in game.mistakes)
        return f"Помилки:\n{bad}\nЖурнал (кінець):\n" + "\n".join(log_lines[-25:])

    def test_plays_correctly(self):
        game, bot, log, secs = self.play(hands=40, seed=11)
        self.assertGreaterEqual(game.hands_done, 39, self.report(game, log))
        self.assertGreater(len(game.decisions), 40)
        self.assertEqual(game.mistakes, [], self.report(game, log))
        self.assertEqual(game.bet, 1500, "бот мав виставити ставку 1500")
        soft_seen = sum(1 for c, *_ in game.decisions if "A" in c)
        print(f"\n  40 роздач за {secs:.0f} с, рішень {len(game.decisions)}, "
              f"з тузом {soft_seen}, помилок 0")

    def test_dealer_ace_as_letter(self):
        game, bot, log, _ = self.play(hands=25, seed=5, dealer_ace_text="A", ace_rate=0.3)
        self.assertEqual(game.mistakes, [], self.report(game, log))

    def test_bar_always_visible(self):
        game, bot, log, _ = self.play(hands=25, seed=7, hide_bar_on_hit=0.0, ace_rate=0.3)
        self.assertEqual(game.mistakes, [], self.report(game, log))

    def test_first_card_not_shown(self):
        """Гра не показує суму після першої карти: бот не знає про туз на старті,
        але не ламається, а після добору знову все знає."""
        game, bot, log, _ = self.play(hands=25, seed=9, show_first_card=False)
        self.assertGreaterEqual(game.hands_done, 24, self.report(game, log))
        for cards, up, dbl, key, exp in game.mistakes:
            self.assertIn("A", cards[:2], "помилка без туза на старті — так не має бути")


if __name__ == "__main__":
    unittest.main(verbosity=2)
