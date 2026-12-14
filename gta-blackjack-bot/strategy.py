"""Базова стратегія блекджеку (кілька колод, без спліту і без здачі).

Дилер: 2..10, туз = 11. Рука гравця: сума + чи вона "м'яка" (туз рахується як 11).
"""

HIT = "hit"
STAND = "stand"
DOUBLE = "double"

ACTION_NAMES = {HIT: "ВЗЯТИ", STAND: "СТОП", DOUBLE: "ПОДВОЇТИ"}


def _double_or(can_double, fallback):
    return DOUBLE if can_double else fallback


def _hard(total, dealer, can_double, h17):
    if total <= 8:
        return HIT
    if total == 9:
        return _double_or(can_double, HIT) if 3 <= dealer <= 6 else HIT
    if total == 10:
        return _double_or(can_double, HIT) if dealer <= 9 else HIT
    if total == 11:
        return _double_or(can_double, HIT) if (dealer <= 10 or h17) else HIT
    if total == 12:
        return STAND if 4 <= dealer <= 6 else HIT
    if total <= 16:
        return STAND if dealer <= 6 else HIT
    return STAND


def _soft(total, dealer, can_double, h17):
    if total <= 12:  # туз+туз (спліту немає) — тільки брати
        return HIT
    if total in (13, 14):
        return _double_or(can_double, HIT) if dealer in (5, 6) else HIT
    if total in (15, 16):
        return _double_or(can_double, HIT) if 4 <= dealer <= 6 else HIT
    if total == 17:
        return _double_or(can_double, HIT) if 3 <= dealer <= 6 else HIT
    if total == 18:
        if 3 <= dealer <= 6 or (h17 and dealer == 2):
            return _double_or(can_double, STAND)
        if dealer in (2, 7, 8):
            return STAND
        return HIT
    if total == 19 and h17 and dealer == 6:
        return _double_or(can_double, STAND)
    return STAND


def decide(total, soft, dealer, can_double, h17=False):
    """Повертає HIT / STAND / DOUBLE."""
    if not 2 <= dealer <= 11:
        raise ValueError(f"дивна карта дилера: {dealer}")
    if total >= 21:
        return STAND
    if soft:
        return _soft(total, dealer, can_double, h17)
    return _hard(total, dealer, can_double, h17)
