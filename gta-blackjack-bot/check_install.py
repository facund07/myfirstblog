"""Перевірка, що все встановилось: бібліотеки, Tesseract і саме розпізнавання."""
import sys


def main():
    tess_only = "--tesseract-only" in sys.argv
    try:
        import vision
    except Exception as e:  # бібліотеки ще не встановлені
        if not tess_only:
            print(f"[!!] Бібліотеки не встановлені: {e}")
        return 1
    exe = vision.find_tesseract()
    if tess_only:
        return 0 if exe else 1

    ok = True
    for mod in ("numpy", "cv2", "mss", "PIL"):
        try:
            __import__(mod)
            print(f"[OK] {mod}")
        except Exception as e:
            ok = False
            print(f"[!!] {mod}: {e}")
    if not exe:
        print("[!!] Tesseract не знайдено")
        return 1
    print(f"[OK] Tesseract: {exe}")

    # пробне розпізнавання намальованої плашки
    try:
        import cv2
        import numpy as np
        from PIL import Image, ImageDraw

        from calibrate import _font

        img = Image.new("RGB", (220, 60), (40, 110, 60))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([10, 10, 150, 46], radius=18, fill=(232, 230, 225))
        d.text((24, 16), "У вас: 18", font=_font(20), fill=(110, 110, 110))
        frame = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
        reader = vision.ValueReader(vision.OCR(exe), [0, 0, 220, 60], vision.parse_hand_total)
        value = reader.read(frame)
        if value == 18:
            print("[OK] Розпізнавання тексту працює")
        else:
            ok = False
            print(f"[!!] Розпізнавання повернуло {value!r} («{reader.last_text}») замість 18")
    except Exception as e:
        ok = False
        print(f"[!!] Пробне розпізнавання не вдалося: {e}")

    if sys.platform == "win32":
        try:
            import keys

            keys.Keyboard()
            print("[OK] Натискання клавіш доступне")
        except Exception as e:
            ok = False
            print(f"[!!] Натискання клавіш: {e}")
    print()
    print("Усе готово!" if ok else "Є проблеми — див. [!!] вище.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
