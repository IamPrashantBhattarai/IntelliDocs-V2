"""Decides which devices may use the API.

This computer may always use it. Any other device, such as a phone, must be paired first:
1. The backend prints a 6-digit code when it starts and is open to the network.
2. The app sends the code to POST /api/pair and gets a long secret key back.
3. The app sends that key with every request.

Only a hash of each key is saved. To forget all phones, delete data/paired_devices.json.
"""
import hashlib
import json
import logging
import os
import secrets
import threading
from typing import List, Optional

from fastapi import Request

import config
from errors import AppError

logger = logging.getLogger("intellidocs.pairing")

THIS_COMPUTER = {"127.0.0.1", "::1"}
# 10.0.2.2 is what the Android emulator calls this computer.
LOCAL_NAMES = {"localhost", "127.0.0.1", "::1", "10.0.2.2"}
MAX_TRIES = 5

_lock = threading.Lock()
_code: Optional[str] = None  # None = pairing is closed
_tries_left = 0


class PairingError(AppError):
    status_code = 403


def open_to_network() -> bool:
    return config.HOST not in LOCAL_NAMES


def new_code() -> str:
    """Open pairing. The code works once, and only until the backend stops."""
    global _code, _tries_left
    with _lock:
        _code = f"{secrets.randbelow(1_000_000):06d}"
        _tries_left = MAX_TRIES
        return _code


def pair(code: str) -> str:
    """Exchange the code for a key. Few tries are allowed, so the code cannot be guessed."""
    global _code, _tries_left
    with _lock:
        if _code is None:
            raise PairingError("Pairing is closed. Restart the backend to get a new code.")
        if not secrets.compare_digest(code.strip().encode(), _code.encode()):
            _tries_left -= 1
            logger.warning("Wrong pairing code, %d tries left", _tries_left)
            if _tries_left == 0:
                _code = None
                raise PairingError("Too many wrong codes. Restart the backend to get a new one.")
            raise PairingError(f"That code is not right. Tries left: {_tries_left}.")
        key = secrets.token_urlsafe(32)
        _save(_saved_hashes() + [_hash(key)])
        _code = None
    logger.info("A new device was paired")
    return key


def is_allowed(request: Request) -> bool:
    # The name is checked too: a website or a tunnel that reaches this computer from
    # outside uses another name, and must not count as this computer.
    if request.client and request.client.host in THIS_COMPUTER and request.url.hostname in LOCAL_NAMES:
        return True
    kind, _, key = request.headers.get("authorization", "").partition(" ")
    return kind.lower() == "bearer" and bool(key) and _hash(key) in _saved_hashes()


# ---- saved keys --------------------------------------------------------------------
def _file():
    return config.DATA_DIR / "paired_devices.json"


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def _saved_hashes() -> List[str]:
    try:
        return json.loads(_file().read_text())
    except FileNotFoundError:
        return []
    except ValueError:
        logger.error("%s is damaged, so no phone is allowed. Delete it and pair again.", _file())
        return []


def _save(hashes: List[str]) -> None:
    _file().parent.mkdir(parents=True, exist_ok=True)
    # Write a new file first, so a crash cannot leave half a file.
    temp = _file().with_suffix(".tmp")
    with os.fdopen(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as out:
        json.dump(hashes, out)
    temp.replace(_file())
