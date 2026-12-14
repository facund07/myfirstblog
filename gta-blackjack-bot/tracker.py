"""Стежить за рукою: чи є в ній туз, що рахується як 11 («м'яка» рука).

Гра показує лише одне число («У вас: 18» і для 10+8, і для туза+7), тому бот
відновлює це з того, як змінювалася сума:
  * поки роздають, перша карта видна окремо: «У вас: 11» → перша карта — туз;
  * після кожної взятої карти:
      - була м'яка і сума зросла → лишилася м'якою, інакше стала твердою;
      - була тверда і сума зросла рівно на 11 → прийшов туз, рука м'яка.
"""

PHASE_IDLE = "idle"          # невідомо (бот щойно ввімкнувся)
PHASE_BETTING = "betting"    # фаза ставки
PHASE_DEALING = "dealing"    # роздають карти
PHASE_PLAYING = "playing"    # я вже прийняв хоча б одне рішення
PHASE_DONE = "done"          # моя рука закінчилась


class HandState:
    def __init__(self, total, soft, certain, note=""):
        self.total = total
        self.soft = soft
        self.certain = certain  # чи точно відомо, м'яка рука чи ні
        self.note = note

    def __eq__(self, other):
        return (self.total, self.soft, self.certain) == (other.total, other.soft, other.certain)

    def __repr__(self):
        return f"HandState({self.total}, soft={self.soft}, certain={self.certain})"


class HandTracker:
    def __init__(self):
        self.hand_no = 0
        self.phase = PHASE_IDLE
        self._new_hand()

    def _new_hand(self):
        self.deal_totals = []
        self._last_seen = None
        self.current = None
        self.pending_card = False
        self.decisions = 0
        self.double_blocked = False

    # ------------------------------------------------ фази

    def start_betting(self):
        """Побачили фазу ставки — почнеться нова роздача."""
        if self.phase != PHASE_BETTING:
            self._new_hand()
            self.hand_no += 1
            self.phase = PHASE_BETTING
            return True
        return False

    def start_dealing(self):
        if self.phase == PHASE_BETTING:
            self.phase = PHASE_DEALING

    def turn_started_unexpectedly(self):
        """Мій хід настав, а фазу ставки ми не бачили (або попередня рука закінчилась)."""
        if self.phase in (PHASE_IDLE, PHASE_DONE):
            self._new_hand()
            self.hand_no += 1
            self.phase = PHASE_DEALING
            return True
        if self.phase == PHASE_BETTING:
            self.phase = PHASE_DEALING
        return False

    def observe_deal_total(self, total):
        """Сума, яку видно під час роздачі (до мого першого рішення).
        Записуємо, лише якщо прочитали те саме двічі поспіль."""
        if self.phase != PHASE_DEALING or total is None:
            return
        if total == self._last_seen and (not self.deal_totals or self.deal_totals[-1] != total):
            self.deal_totals.append(total)
        self._last_seen = total

    # ------------------------------------------------ стан руки

    def _initial_state(self, total):
        seq = [t for t in self.deal_totals if t != total]
        # шукаємо з кінця суму однієї першої карти (2..11), яка узгоджується з поточною
        for first in reversed(seq):
            if not 2 <= first <= 11:
                continue
            if first == 11:
                if 12 <= total <= 21:
                    second = "туз" if total == 12 else str(total - 11)
                    return HandState(total, True, True, f"туз + {second}")
                continue
            second = total - first
            if second == 11:
                return HandState(total, True, True, f"{first} + туз")
            if 2 <= second <= 10:
                return HandState(total, False, True, f"{first} + {second}")
        return HandState(total, False, False, "перші карти не побачив — вважаю, що туза немає")

    def _after_card(self, prev, total):
        if prev.soft:
            if total > prev.total:
                return HandState(total, True, prev.certain, "туз і далі рахується як 11")
            return HandState(total, False, prev.certain, "туз тепер рахується як 1")
        if total - prev.total == 11:
            return HandState(total, True, True, "прийшов туз")
        return HandState(total, False, prev.certain, "")

    def state_for(self, total):
        """Стан руки для поточного рішення (сума прочитана стабільно)."""
        if self.current is None:
            self.current = self._initial_state(total)
        elif self.pending_card or total != self.current.total:
            self.current = self._after_card(self.current, total)
        self.pending_card = False
        return self.current

    def can_double_guess(self):
        """Якщо кнопку «Подвоїти» не калібрували: подвоювати можна лише першим рішенням."""
        return self.decisions == 0 and not self.double_blocked

    def action_registered(self, card_expected=True):
        """Гра відреагувала на моє рішення."""
        self.decisions += 1
        self.phase = PHASE_PLAYING
        self.pending_card = card_expected

    def hand_finished(self):
        self.phase = PHASE_DONE
