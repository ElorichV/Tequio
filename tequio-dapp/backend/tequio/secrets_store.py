"""Secretos en SSM Parameter Store (SecureString). Nunca se registran en logs ni se devuelven al cliente."""
from __future__ import annotations

import os
import time
from functools import lru_cache

import boto3

from . import config

_CACHE: dict[str, tuple[float, str]] = {}
_TTL = 300


@lru_cache(maxsize=1)
def _ssm():
    return boto3.client("ssm", region_name=os.environ.get("AWS_REGION", "us-east-1"))


def reset_cache() -> None:
    _CACHE.clear()
    _ssm.cache_clear()


def path(*parts: str) -> str:
    return "/".join([config.ssm_prefix(), *parts])


def account_path(account_id: str, *parts: str) -> str:
    return path("accounts", account_id, *parts)


def get(name: str) -> str | None:
    hit = _CACHE.get(name)
    if hit and hit[0] > time.time():
        return hit[1]
    try:
        value = _ssm().get_parameter(Name=name, WithDecryption=True)["Parameter"]["Value"]
    except _ssm().exceptions.ParameterNotFound:
        return None
    _CACHE[name] = (time.time() + _TTL, value)
    return value


def put(name: str, value: str) -> None:
    _ssm().put_parameter(Name=name, Value=value, Type="SecureString", Overwrite=True)
    _CACHE[name] = (time.time() + _TTL, value)


def delete(name: str) -> None:
    _CACHE.pop(name, None)
    try:
        _ssm().delete_parameter(Name=name)
    except _ssm().exceptions.ParameterNotFound:
        pass


def get_or_create(name: str, factory) -> str:
    value = get(name)
    if value is None:
        value = factory()
        put(name, value)
    return value
