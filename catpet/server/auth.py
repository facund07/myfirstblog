"""Перевірка Telegram initData (HMAC-SHA256, ключ "WebAppData").

Довіряти можна лише сирому initData після перевірки підпису —
initDataUnsafe на клієнті легко підробити.
https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
"""

import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl


class AuthError(Exception):
    pass


def validate_init_data(raw: str, bot_token: str, max_age: int = 24 * 3600) -> dict:
    """Повертає dict з полями initData (user вже розпарсений) або кидає AuthError."""
    if not raw:
        raise AuthError("no init data")
    fields = dict(parse_qsl(raw, keep_blank_values=True, strict_parsing=False))
    received = fields.pop("hash", None)
    if not received:
        raise AuthError("no hash")
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    calc = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calc, received):
        raise AuthError("bad signature")
    try:
        auth_date = int(fields.get("auth_date", "0"))
    except ValueError:
        raise AuthError("bad auth_date")
    if time.time() - auth_date > max_age:
        raise AuthError("expired")
    if "user" in fields:
        fields["user"] = json.loads(fields["user"])
    return fields


def sign_init_data(fields: dict, bot_token: str) -> str:
    """Для тестів: створює валідний initData-рядок."""
    from urllib.parse import urlencode

    fields = {k: (json.dumps(v) if isinstance(v, dict) else str(v)) for k, v in fields.items()}
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)
