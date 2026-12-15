"""Configuración por variables de entorno. Nada de secretos aquí: los secretos viven en SSM."""
from __future__ import annotations

import os


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def pey_mode() -> str:
    mode = env("PEY_MODE", "mock").lower()
    if mode not in {"mock", "live"}:
        raise RuntimeError("PEY_MODE must be mock or live")
    return mode


def table_name() -> str:
    return env("TABLE_NAME", "TequioTable")


def pey_base_url() -> str:
    return env("PEY_API_BASE_URL", "https://api.pey.mx").rstrip("/")


def demo_account_id() -> str:
    return env("DEMO_ACCOUNT_ID", "puesto-rosa-01")


def allow_simulation() -> bool:
    return pey_mode() == "mock" or flag("ALLOW_DEMO_SIMULATION")


def allow_signup() -> bool:
    return flag("ALLOW_SIGNUP", True)


def qr_expiration_seconds() -> int:
    return max(360, int(env("QR_EXPIRATION_SECONDS", "600")))


def ssm_prefix() -> str:
    return env("SSM_PREFIX", "/tequio").rstrip("/")


def public_base_url() -> str:
    return env("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/")


def registry_address() -> str:
    return env("TEQUIO_REGISTRY_ADDRESS")


def explorer_base() -> str:
    return env("EXPLORER_BASE_URL", "https://sepolia.basescan.org").rstrip("/")


def relayer_mode() -> str:
    """mock: hashes simulados; live: firma y envía a Base Sepolia; off: no procesa."""
    return env("RELAYER_MODE", "mock" if pey_mode() == "mock" else "live").lower()


def rpc_urls() -> list[str]:
    urls = [env("BASE_SEPOLIA_RPC_URL", "https://sepolia.base.org"), env("BASE_SEPOLIA_FALLBACK_RPC_URL")]
    return [u for u in urls if u]


def udi_value_mxn() -> float | None:
    raw = env("UDI_VALUE_MXN")
    return float(raw) if raw else None


def ws_callback_url() -> str:
    return env("WS_CALLBACK_URL")


def sales_per_hour_limit() -> int:
    return int(env("DEMO_SALES_PER_HOUR", "30"))
