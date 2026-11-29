import hashlib
import logging
import os
import re
from datetime import datetime, timezone, timedelta

import bcrypt
import httpx
import nh3
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from fastapi import HTTPException, Request

logger = logging.getLogger(__name__)

ENVIRONMENT = os.environ.get("ENVIRONMENT", "development").lower()
IS_PRODUCTION = ENVIRONMENT == "production"

# ---------- Password hashing (Argon2id, legacy bcrypt compatible) ----------
_ph = PasswordHasher()  # argon2id, OWASP-compliant defaults


def hash_password(password: str) -> str:
    return _ph.hash(password)


_DUMMY_HASH = _ph.hash("dummy-password-for-timing-equalization")


def verify_dummy(plain: str) -> None:
    verify_password(plain, _DUMMY_HASH)


def verify_password(plain: str, hashed: str) -> bool:
    if not hashed:
        return False
    if hashed.startswith("$argon2"):
        try:
            return _ph.verify(hashed, plain)
        except (VerifyMismatchError, InvalidHashError):
            return False
    # Legacy bcrypt: bcrypt only uses the first 72 bytes
    try:
        return bcrypt.checkpw(plain.encode("utf-8")[:72], hashed.encode("utf-8"))
    except ValueError:
        return False


def needs_rehash(hashed: str) -> bool:
    if not hashed.startswith("$argon2"):
        return True
    try:
        return _ph.check_needs_rehash(hashed)
    except InvalidHashError:
        return True


# ---------- Password policy ----------
PASSWORD_MIN = 15
PASSWORD_MAX = 128
_COMMON = {
    "password", "passwordpassword", "123456789012345", "1234567890123456", "qwertyuiopasdfg",
    "qwertyuiopasdfghjkl", "iloveyouiloveyou", "passwordpassword1", "adminadminadmin",
    "letmeinletmeinletmein", "welcomewelcomewelcome", "abcdefghijklmnop", "aaaaaaaaaaaaaaa",
    "correcthorsebatterystaple", "trustno1trustno1", "passw0rdpassw0rd", "qwerty123456789",
    "1q2w3e4r5t6y7u8i", "zaq12wsxcde34rfv", "changemechangeme", "artestramas3d", "filamentprofit",
}
_WEAK_WORDS = ("password", "qwerty", "123456", "admin", "artestramas", "filament", "letmein", "welcome")


def _is_sequence(s: str) -> bool:
    if len(set(s)) <= 3:
        return True
    diffs = {ord(b) - ord(a) for a, b in zip(s, s[1:])}
    return len(diffs) == 1 and diffs.pop() in (1, -1, 0)


async def _pwned_count(password: str) -> int:
    sha1 = hashlib.sha1(password.encode("utf-8")).hexdigest().upper()
    prefix, suffix = sha1[:5], sha1[5:]
    try:
        async with httpx.AsyncClient(timeout=3.0) as c:
            r = await c.get(f"https://api.pwnedpasswords.com/range/{prefix}", headers={"Add-Padding": "true"})
        if r.status_code != 200:
            return 0
        for line in r.text.splitlines():
            h, _, n = line.partition(":")
            if h == suffix:
                return int(n or 0)
    except Exception:
        logger.warning("Controllo password compromesse non disponibile (fail-open)")
    return 0


async def validate_new_password(password: str, email: str = "", name: str = "") -> None:
    if len(password) < PASSWORD_MIN:
        raise HTTPException(status_code=400, detail=f"La password deve avere almeno {PASSWORD_MIN} caratteri (puoi usare una frase con spazi)")
    if len(password) > PASSWORD_MAX:
        raise HTTPException(status_code=400, detail=f"La password puo' avere al massimo {PASSWORD_MAX} caratteri")
    low = re.sub(r"\s+", "", password.lower())
    local = (email or "").split("@")[0].lower()
    if (low in _COMMON or _is_sequence(low)
            or (len(local) >= 4 and local in low and len(low) - len(local) < 8)
            or (name and len(name) >= 4 and name.lower().replace(" ", "") == low)
            or any(w in low and len(low) - len(w) < 8 for w in _WEAK_WORDS)):
        raise HTTPException(status_code=400, detail="Password troppo prevedibile: scegli una frase meno comune")
    if await _pwned_count(password) > 0:
        raise HTTPException(status_code=400, detail="Questa password compare in violazioni di dati note: scegline un'altra")


# ---------- Tokens ----------
def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ---------- Rate limiting (MongoDB, survives restarts) ----------
RL_MAX = 5
RL_WINDOW = timedelta(minutes=15)


TRUSTED_PROXY_HOPS = int(os.environ.get("TRUSTED_PROXY_HOPS", "1"))


def client_ip(request: Request) -> str:
    # X-Forwarded-For: ogni proxy fidato aggiunge l'IP a destra; i valori a sinistra sono forniti dal client
    xff = [p.strip() for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    if xff and TRUSTED_PROXY_HOPS > 0:
        return xff[-min(TRUSTED_PROXY_HOPS, len(xff))]
    return request.client.host if request.client else "unknown"


async def ensure_rate_limit_indexes(db):
    await db.rate_limits.create_index("key", unique=True)
    await db.rate_limits.create_index("expires_at", expireAfterSeconds=0)


async def rl_check(db, key: str, limit: int = RL_MAX):
    doc = await db.rate_limits.find_one({"key": key})
    now = datetime.now(timezone.utc)
    if doc and doc.get("count", 0) >= limit and doc["expires_at"].replace(tzinfo=timezone.utc) > now:
        mins = max(1, int((doc["expires_at"].replace(tzinfo=timezone.utc) - now).total_seconds() // 60) + 1)
        raise HTTPException(status_code=429, detail=f"Troppi tentativi. Riprova tra {mins} minuti.")


async def rl_hit(db, key: str):
    now = datetime.now(timezone.utc)
    doc = await db.rate_limits.find_one({"key": key})
    if not doc or doc["expires_at"].replace(tzinfo=timezone.utc) <= now:
        await db.rate_limits.update_one({"key": key}, {"$set": {"count": 1, "expires_at": now + RL_WINDOW}}, upsert=True)
    else:
        await db.rate_limits.update_one({"key": key}, {"$inc": {"count": 1}, "$set": {"expires_at": now + RL_WINDOW}})


async def rl_reset(db, key: str):
    await db.rate_limits.delete_one({"key": key})


# ---------- HTML sanitization (news content) ----------
_ALLOWED_TAGS = {
    "p", "br", "hr", "h1", "h2", "h3", "h4", "h5", "h6", "strong", "b", "em", "i", "u", "s", "blockquote",
    "ul", "ol", "li", "a", "img", "figure", "figcaption", "table", "thead", "tbody", "tr", "th", "td",
    "code", "pre", "span", "div", "iframe", "video", "source",
}
_ALLOWED_ATTRS = {
    "a": {"href", "title", "target"}, "img": {"src", "alt", "title", "width", "height", "loading"},
    "iframe": {"src", "width", "height", "allow", "allowfullscreen", "frameborder", "title"},
    "video": {"src", "controls", "width", "height", "poster"}, "source": {"src", "type"},
    "td": {"colspan", "rowspan"}, "th": {"colspan", "rowspan"}, "*": {"class", "style"},
}
_IFRAME_HOSTS = ("https://www.youtube.com/", "https://www.youtube-nocookie.com/", "https://player.vimeo.com/")


def _attr_filter(tag, attr, value):
    if tag == "iframe" and attr == "src" and not value.startswith(_IFRAME_HOSTS):
        return None
    if attr == "style" and re.search(r"expression|url\s*\(|javascript:", value, re.I):
        return None
    return value


def sanitize_html(html: str) -> str:
    if not html:
        return ""
    return nh3.clean(html, tags=_ALLOWED_TAGS, attributes=_ALLOWED_ATTRS, attribute_filter=_attr_filter,
                     url_schemes={"http", "https", "mailto"}, link_rel="noopener noreferrer")
