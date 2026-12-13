from __future__ import annotations

import secrets
import time
from datetime import datetime, timezone

_CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def ulid() -> str:
    ts = int(time.time() * 1000)
    value = (ts << 80) | secrets.randbits(80)
    out = []
    for _ in range(26):
        out.append(_CROCKFORD[value & 31])
        value >>= 5
    return "".join(reversed(out))


def num_ref() -> str:
    """numRef de 6 dígitos, nunca "0" (hallazgo de producción: sin numRef el banco rechaza)."""
    return str(100000 + secrets.randbelow(900000))


def otp6() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def now_ts() -> int:
    return int(time.time())


def iso(ts: float | None = None) -> str:
    dt = datetime.fromtimestamp(ts if ts is not None else time.time(), tz=timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def iso_ms(ts: float | None = None) -> str:
    dt = datetime.fromtimestamp(ts if ts is not None else time.time(), tz=timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


def local_date(ts: float | None = None) -> str:
    """Fecha de la libreta en hora de CDMX (UTC-6, sin horario de verano desde 2022)."""
    t = (ts if ts is not None else time.time()) - 6 * 3600
    return datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m-%d")
