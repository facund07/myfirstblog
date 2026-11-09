"""Запуск: python -m unittest discover -s tests   (з папки catpet/)"""

import os
import tempfile
import time
import unittest
from datetime import datetime

os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ.setdefault("BOT_TOKEN", "")

from server import game, main  # noqa: E402
from server.auth import AuthError, sign_init_data, validate_init_data  # noqa: E402
from server.game import GameError  # noqa: E402

TOKEN = "123456:TEST-token"


def kyiv(*args) -> float:
    return datetime(*args, tzinfo=game.TZ).timestamp()


class AuthTest(unittest.TestCase):
    def test_valid_and_tampered(self):
        raw = sign_init_data({"auth_date": int(time.time()), "user": {"id": 42, "first_name": "Оля"}}, TOKEN)
        self.assertEqual(validate_init_data(raw, TOKEN)["user"]["id"], 42)
        with self.assertRaises(AuthError):
            validate_init_data(raw.replace("42", "43"), TOKEN)
        with self.assertRaises(AuthError):
            validate_init_data(raw, "other:token")

    def test_expired(self):
        raw = sign_init_data({"auth_date": int(time.time()) - 3 * 86400, "user": {"id": 1}}, TOKEN)
        with self.assertRaises(AuthError):
            validate_init_data(raw, TOKEN)


class GameTest(unittest.TestCase):
    def setUp(self):
        self.db = main.db
        self.db.run("DELETE FROM users")
        for t in ("pairs", "meals", "scores", "events"):
            self.db.run(f"DELETE FROM {t}")
        self.a = self.db.upsert_user(1, "Віталік", None)
        self.b = self.db.upsert_user(2, "Оля", None)
        pair = game.create_pair(self.db, self.a)
        self.code = pair["invite_code"]
        game.join_pair(self.db, self.db.get_user(2), self.code)
        self.pid = pair["id"]
        game.setup_pet(self.db, self.pair(), "Мурчик", "2026-06-15", "m")

    def pair(self):
        return self.db.get_pair(self.pid)

    def test_third_member_rejected(self):
        c = self.db.upsert_user(3, "Третій", None)
        with self.assertRaises(GameError):
            game.join_pair(self.db, c, self.code)

    def test_meal_slots(self):
        self.assertEqual(game.meal_slot(game.now_local(kyiv(2026, 11, 9, 8))), ("2026-11-09", "morning"))
        self.assertEqual(game.meal_slot(game.now_local(kyiv(2026, 11, 9, 19))), ("2026-11-09", "evening"))
        self.assertEqual(game.meal_slot(game.now_local(kyiv(2026, 11, 10, 2))), ("2026-11-09", "evening"))

    def test_two_meals_per_day(self):
        a, b = self.db.get_user(1), self.db.get_user(2)
        game.feed_meal(self.db, self.pair(), a, kyiv(2026, 11, 9, 8))
        with self.assertRaises(GameError):  # партнер не може дати другий сніданок
            game.feed_meal(self.db, self.pair(), b, kyiv(2026, 11, 9, 10))
        game.feed_meal(self.db, self.pair(), b, kyiv(2026, 11, 9, 19))
        meals = game.meals_today(self.db, self.pid, kyiv(2026, 11, 9, 20))
        self.assertEqual((meals["morning"], meals["evening"]), (1, 2))

    def test_decay(self):
        p = self.pair()
        p["satiety"], p["last_tick"] = 100, time.time() - 10 * 3600
        self.db.save_pair(p, "satiety", "last_tick")
        p = game.tick(self.db, self.pair())
        self.assertAlmostEqual(p["satiety"], 60, delta=1)

    def test_game_score_capped_and_coop_bonus(self):
        a, b = self.db.get_user(1), self.db.get_user(2)
        t = time.time()
        r = game.finish_game(self.db, self.pair(), a, 10_000, t)
        self.assertEqual(r["score"], game.GAME_MAX_SCORE)
        self.assertEqual(r["bonus"], 0)  # друга половинка ще не грала
        with self.assertRaises(GameError):  # занадто швидко
            game.finish_game(self.db, self.pair(), a, 5, t + 1)
        r = game.finish_game(self.db, self.pair(), b, 5, t + 2)
        self.assertEqual(r["bonus"], game.COOP_BONUS)
        r = game.finish_game(self.db, self.pair(), b, 5, t + 60)
        self.assertEqual(r["bonus"], 0)  # бонус лише раз на день

    def test_buy_and_equip(self):
        p = self.pair()
        p["coins"] = 100
        self.db.save_pair(p, "coins")
        game.buy(self.db, self.pair(), self.a, "bow")
        p = self.pair()
        self.assertEqual((p["coins"], p["equipped"]["hat"]), (80, "bow"))
        with self.assertRaises(GameError):
            game.buy(self.db, self.pair(), self.a, "crown")  # 120 > 80
        game.equip(self.db, self.pair(), "hat", None)
        self.assertNotIn("hat", self.pair()["equipped"])
        with self.assertRaises(GameError):
            game.equip(self.db, self.pair(), "hat", "crown")  # не куплено

    def test_morning_prediction_once_at_nine(self):
        self.assertEqual(main.scheduler_step(kyiv(2026, 11, 9, 8, 59)), [])
        sent = main.scheduler_step(kyiv(2026, 11, 9, 9, 0))
        self.assertEqual(len(sent), 1)
        self.assertIn("Мур-гороскоп", sent[0][1])
        self.assertEqual(main.scheduler_step(kyiv(2026, 11, 9, 9, 30)), [])

    def test_birthday_bonus(self):
        coins = self.pair()["coins"]
        sent = main.scheduler_step(kyiv(2027, 6, 15, 9, 1))
        self.assertTrue(any("день народження" in t for _, t in sent))
        self.assertEqual(self.pair()["coins"], coins + 50)

    def test_feeding_reminders(self):
        main.scheduler_step(kyiv(2026, 11, 9, 9, 0))  # передбачення
        sent = main.scheduler_step(kyiv(2026, 11, 9, 12, 5))
        self.assertTrue(any("сніданок" in t for _, t in sent))
        self.assertEqual(main.scheduler_step(kyiv(2026, 11, 9, 12, 30)), [])  # не спамимо
        game.feed_meal(self.db, self.pair(), self.a, kyiv(2026, 11, 9, 19))
        self.assertEqual(main.scheduler_step(kyiv(2026, 11, 9, 20, 5)), [])  # вечерю вже дали


if __name__ == "__main__":
    unittest.main()
