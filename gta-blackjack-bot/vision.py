"""Зір бота: знімок екрана, читання чисел (Tesseract) і пошук кнопок за зразком."""
import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

IS_WINDOWS = sys.platform == "win32"


# ---------------------------------------------------------------- екран

class Screen:
    """Знімає вказаний монітор. Повертає кадр BGR (numpy)."""

    def __init__(self, monitor=1):
        import mss  # імпорт тут, щоб тести працювали без mss

        if IS_WINDOWS:  # справжні пікселі навіть при масштабі Windows 125–150%
            import ctypes
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(2)
            except Exception:
                try:
                    ctypes.windll.user32.SetProcessDPIAware()
                except Exception:
                    pass
        self._sct = mss.mss()
        monitors = self._sct.monitors
        if monitor >= len(monitors):
            monitor = 1
        self.monitor = monitors[monitor]

    @property
    def size(self):
        return self.monitor["width"], self.monitor["height"]

    def grab(self):
        shot = np.asarray(self._sct.grab(self.monitor))
        return cv2.cvtColor(shot, cv2.COLOR_BGRA2BGR)


def crop(frame, region, pad=0):
    x, y, w, h = region
    H, W = frame.shape[:2]
    x0, y0 = max(0, x - pad), max(0, y - pad)
    x1, y1 = min(W, x + w + pad), min(H, y + h + pad)
    return frame[y0:y1, x0:x1]


def region_diff(a, b):
    """Середня різниця яскравості двох вирізок (0..255)."""
    if a is None or b is None or a.shape != b.shape:
        return 255.0
    ga = cv2.cvtColor(a, cv2.COLOR_BGR2GRAY) if a.ndim == 3 else a
    gb = cv2.cvtColor(b, cv2.COLOR_BGR2GRAY) if b.ndim == 3 else b
    return float(np.mean(cv2.absdiff(ga, gb)))


# ---------------------------------------------------------------- пошук кнопок

class TemplateDetector:
    """Шукає зразок (вирізку кнопки) біля місця, де його запам'ятали."""

    def __init__(self, template_bgr, region, margin=(300, 40), threshold=0.75):
        self.template = cv2.cvtColor(template_bgr, cv2.COLOR_BGR2GRAY)
        self.region = list(region)
        self.margin = margin
        self.threshold = threshold

    @classmethod
    def from_config(cls, cfg, name, base_dir):
        info = cfg["templates"].get(name)
        if not info:
            return None
        path = Path(base_dir) / info["file"]
        img = cv2.imread(str(path))
        if img is None:
            raise FileNotFoundError(f"немає файлу зразка {path} — запусти калібрування")
        thr = info.get("threshold") or cfg["match_threshold"]
        return cls(img, info["region"], tuple(cfg["search_margin"]), thr)

    def score(self, frame):
        x, y, w, h = self.region
        mx, my = self.margin
        H, W = frame.shape[:2]
        x0, y0 = max(0, x - mx), max(0, y - my)
        x1, y1 = min(W, x + w + mx), min(H, y + h + my)
        area = frame[y0:y1, x0:x1]
        th, tw = self.template.shape[:2]
        if area.shape[0] < th or area.shape[1] < tw:
            return 0.0
        gray = cv2.cvtColor(area, cv2.COLOR_BGR2GRAY)
        res = cv2.matchTemplate(gray, self.template, cv2.TM_CCOEFF_NORMED)
        res = np.nan_to_num(res, nan=0.0, posinf=0.0, neginf=0.0)
        return float(res.max())

    def visible(self, frame):
        return self.score(frame) >= self.threshold


# ---------------------------------------------------------------- Tesseract

def _registry_dirs():
    if not IS_WINDOWS:
        return []
    import winreg

    found = []
    for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for sub in (r"SOFTWARE\Tesseract-OCR", r"SOFTWARE\WOW6432Node\Tesseract-OCR"):
            try:
                with winreg.OpenKey(root, sub) as key:
                    found.append(winreg.QueryValueEx(key, "InstallDir")[0])
            except OSError:
                pass
    return found


def find_tesseract(preferred=""):
    candidates = [preferred, shutil.which("tesseract")]
    if IS_WINDOWS:
        env = os.environ
        for base in (env.get("ProgramFiles"), env.get("ProgramFiles(x86)"),
                     env.get("LOCALAPPDATA"), os.path.join(env.get("LOCALAPPDATA", ""), "Programs")):
            if base:
                candidates.append(os.path.join(base, "Tesseract-OCR", "tesseract.exe"))
        candidates += [os.path.join(d, "tesseract.exe") for d in _registry_dirs()]
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return None


class OCR:
    """Розпізнавання тексту через tesseract.exe (з кешем однакових картинок)."""

    def __init__(self, exe):
        if not exe:
            raise RuntimeError("Tesseract не знайдено. Запусти 1_INSTALL.bat ще раз.")
        self.exe = exe
        self._cache = {}
        self._flags = 0x08000000 if IS_WINDOWS else 0  # CREATE_NO_WINDOW
        import tempfile
        self._tmp = os.path.join(tempfile.gettempdir(), f"bjbot_ocr_{os.getpid()}.png")
        # для маленьких картинок один потік значно швидший за багато
        self._env = dict(os.environ, OMP_THREAD_LIMIT="1")

    def text(self, img, psm=7, whitelist=None):
        ok, png = cv2.imencode(".png", img)
        data = png.tobytes()
        key = (hashlib.md5(data).hexdigest(), psm, whitelist)
        if key in self._cache:
            return self._cache[key]
        # картинку передаємо через тимчасовий файл — так працюють усі збірки Tesseract
        with open(self._tmp, "wb") as f:
            f.write(data)
        cmd = [self.exe, self._tmp, "stdout", "--psm", str(psm), "-l", "eng",
               "-c", "load_system_dawg=0", "-c", "load_freq_dawg=0"]
        if whitelist:
            cmd += ["-c", f"tessedit_char_whitelist={whitelist}"]
        try:
            out = subprocess.run(cmd, capture_output=True, timeout=10, creationflags=self._flags,
                                 env=self._env)
            txt = out.stdout.decode("utf-8", "ignore").strip()
        except (subprocess.TimeoutExpired, OSError):
            txt = ""
        if len(self._cache) > 3000:
            self._cache.clear()
        self._cache[key] = txt
        return txt


def _to_gray_scaled(crop_bgr, target_h=96):
    gray = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)
    scale = min(10.0, max(1.0, target_h / max(gray.shape[0], 1)))
    return cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)


def _finish(text_mask):
    """text_mask: 255 там, де текст. Повертає чорний текст на білому з полями."""
    img = 255 - text_mask
    return cv2.copyMakeBorder(img, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)


def _pill_variant(gray):
    """Знаходить плашку (фон під текстом), прибирає все поза нею і відділяє текст."""
    h, w = gray.shape
    band = gray[h // 3: max(h // 3 + 1, 2 * h // 3), :]
    bg = float(np.median(band))
    near = (np.abs(gray.astype(np.int16) - bg) < 35).astype(np.uint8)
    # «зашиваємо» літери, щоб плашка стала однією плямою
    k = max(3, h // 8) | 1
    near = cv2.morphologyEx(near, cv2.MORPH_CLOSE, np.ones((k, k), np.uint8))
    n, labels, stats, _ = cv2.connectedComponentsWithStats(near, connectivity=4)
    if n <= 1:
        return None
    # компонента фону, яка найбільше займає центральну смугу
    mid = labels[h // 3: max(h // 3 + 1, 2 * h // 3), :]
    counts = np.bincount(mid.ravel(), minlength=n)
    counts[0] = 0
    lab = int(np.argmax(counts))
    comp = (labels == lab).astype(np.uint8)
    contours, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    hull = cv2.convexHull(max(contours, key=cv2.contourArea))
    inside = np.zeros_like(comp)
    cv2.fillPoly(inside, [hull], 1)
    # відступаємо від краю плашки, щоб її контур не читався як «(» чи «)»
    e = max(3, h // 9) | 1
    inside = cv2.erode(inside, np.ones((e, e), np.uint8))
    work = gray.copy()
    work[inside == 0] = int(bg)
    if bg >= 128:   # світла плашка, темний текст
        mask = ((work < bg - 30) & (inside == 1))
        vals = work[mask]
        if vals.size < 10:
            return None
        thr, _ = cv2.threshold(work[inside == 1].reshape(-1, 1), 0, 255,
                               cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        text = ((work < min(thr, bg - 30)) & (inside == 1))
    else:           # темна плашка, світлий текст
        thr, _ = cv2.threshold(work[inside == 1].reshape(-1, 1), 0, 255,
                               cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        text = ((work > max(thr, bg + 30)) & (inside == 1))
    if text.sum() < 10:
        return None
    return _finish(text.astype(np.uint8) * 255)


def _otsu_variant(gray):
    """Простий поріг: текст — це менша частина пікселів."""
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if np.mean(binary) > 127:  # більшість біла → текст темний
        binary = 255 - binary
    return _finish(binary)


def _morph_variants(gray):
    ks = max(9, int(gray.shape[0] * 0.3)) | 1
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (ks, ks))
    out = []
    for op in (cv2.MORPH_BLACKHAT, cv2.MORPH_TOPHAT):
        resp = cv2.morphologyEx(gray, op, kernel)
        if float(resp.max()) < 25:
            continue
        _, binary = cv2.threshold(resp, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        out.append(_finish(binary))
    return out


def text_images(crop_bgr):
    """Варіанти картинки «чорний текст на білому» для OCR, від найнадійнішого.

    Працює і для світлої плашки з темним текстом («У вас»), і для темної з білим («Дилер»).
    """
    if crop_bgr is None or crop_bgr.size == 0:
        return []
    gray = _to_gray_scaled(crop_bgr)
    out = []
    pill = _pill_variant(gray)
    if pill is not None:
        out.append(pill)
    out += _morph_variants(gray)
    big = _pill_variant(_to_gray_scaled(crop_bgr, 150))
    if big is not None:
        out.append(big)
    return out


# ---------------------------------------------------------------- розбір чисел

_FIX = str.maketrans({"O": "0", "o": "0", "D": "0", "Q": "0", "l": "1", "I": "1", "|": "1",
                      "i": "1", "]": "1", "[": "1", "!": "1", "S": "5", "s": "5", "Z": "2",
                      "z": "2", "B": "8", "g": "9", "q": "9", "T": "7"})


def _after_colon(text):
    m = re.search(r"[:;](.*)$", text)
    return m.group(1) if m else None


def _value_part(text, strict=False):
    """Значення після двокрапки: перше «слово» (strict=False — з виправленням схожих літер)."""
    tail = _after_colon(text)
    if tail is None:
        if not strict:
            return "", False  # без двокрапки «вгадувати» літери не будемо
        tokens = text.split()[-1:]  # двокрапку не розпізнано — останнє «слово»
    else:
        tokens = tail.split()
    if not tokens:
        return "", False
    tokens = [re.sub(r"^[^\w/]+|[^\w/]+$", "", t) for t in tokens]
    tokens = [t for t in tokens if t]
    if not tokens:
        return "", False
    ace = tokens[0].upper() == "A"
    first = tokens[0] if strict else tokens[0].translate(_FIX)
    # «1 8» → «18», але «2 Ди» → «2»
    if len(tokens) > 1 and len(first) == 1 and first.isdigit() \
            and len(tokens[1]) == 1 and tokens[1].isdigit():
        first += tokens[1]
    return first, ace


def parse_hand_total(text, strict=False):
    """«У вас: 18» → 18. Повертає None, якщо прочитано щось дивне."""
    tail, _ = _value_part(text, strict)
    m = re.fullmatch(r"(\d{1,2})(?:/(\d{1,2}))?", tail)
    if not m:
        return None
    a = int(m.group(1))
    if m.group(2):  # «8/18» — беремо більше, якщо не перебір
        b = int(m.group(2))
        a = max(a, b) if max(a, b) <= 21 else min(a, b)
    return a if 2 <= a <= 30 else None


def parse_dealer(text, strict=False):
    """«Дилер: 5» → 5; туз («A», «11», «1/11») → 11."""
    tail, ace = _value_part(text, strict)
    if ace:
        return 11
    m = re.fullmatch(r"(\d{1,2})(?:/(\d{1,2}))?", tail)
    if not m:
        return None
    nums = [int(g) for g in m.groups() if g]
    if 11 in nums or nums == [1]:
        return 11
    v = nums[0]
    return v if 2 <= v <= 10 else None


def parse_money(text, strict=False):
    """«5 000» / «1,250,000» → ціле число."""
    t = text if strict else text.translate(_FIX)
    groups = re.findall(r"\d{1,3}(?:[ ,.]\d{3})+|\d+", t)
    if not groups:
        return None
    best = max(groups, key=lambda g: len(re.sub(r"\D", "", g)))
    return int(re.sub(r"\D", "", best))


class ValueReader:
    """Читає число з області екрана."""

    def __init__(self, ocr, region, parser):
        self.ocr = ocr
        self.region = region
        self.parser = parser
        self.last_text = ""
        self.money = parser is parse_money

    def read(self, frame):
        if not self.region:
            return None
        if self.money:
            return self._read_money(frame)
        texts, loose = [], []
        for img in text_images(crop(frame, self.region)):
            txt = self.ocr.text(img)
            texts.append(txt)
            value = self.parser(txt, strict=True)
            if value is None:
                continue
            if _after_colon(txt) is not None:  # «...: 18» — надійне читання
                self.last_text = txt
                return value
            if value in loose:                 # без двокрапки — потрібне підтвердження
                self.last_text = txt
                return value
            loose.append(value)
        self.last_text = texts[0] if texts else ""
        # пробуємо з виправленням схожих літер (лише якщо двокрапку видно)
        for txt in texts:
            value = self.parser(txt)
            if value is not None:
                return value
        return None

    def _read_money(self, frame):
        """Гроші: лише цифри; принаймні два різні варіанти картинки мають дати те саме."""
        part = crop(frame, self.region)
        if part.size == 0:
            return None
        images = [_otsu_variant(_to_gray_scaled(part))] + text_images(part)
        seen = []
        self.last_text = ""
        for img in images:
            txt = self.ocr.text(img, whitelist="0123456789 ,.")
            self.last_text = self.last_text or txt
            value = parse_money(txt, strict=True)
            if value is None:
                continue
            if value in seen:
                self.last_text = txt
                return value
            seen.append(value)
        return None
