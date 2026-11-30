"""Passwords, tokens, the one-time setup code, and the login throttle.

Everything here is about the login code, which gets a second reading from an Opus 5.5 worker in M0
(bbq Q2). Nothing secret is stored in the clear: passwords are Argon2 hashes, session tokens and
join codes are stored as SHA-256 hashes of long random values.
"""

import hashlib
import hmac
import logging
import secrets
import sys
import time
from collections import defaultdict, deque
from collections.abc import Callable

from pwdlib import PasswordHash

log = logging.getLogger("erelong.setup")

PASSWORD_MIN = 10
PASSWORD_MAX = 128

_hasher = PasswordHash.recommended()  # Argon2id
# Checked when the name is unknown, so a missing name costs the same time as a wrong password.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if password_hash is None:
        _hasher.verify(password, _DUMMY_HASH)
        return False
    return _hasher.verify(password, password_hash)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# No 0/O, 1/I/L, so a code read off a log or a screen survives being typed.
_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def _make_code(groups: int, size: int) -> str:
    return "-".join(
        "".join(secrets.choice(_CODE_ALPHABET) for _ in range(size)) for _ in range(groups)
    )


def normalize_code(code: str) -> str:
    return "".join(ch for ch in code.upper() if ch.isalnum())


def new_join_code() -> str:
    """16 characters of 31 symbols: about 79 bits."""
    return _make_code(4, 4)


class SetupCode:
    """The code that proves a person can read the server's log (ADR-012).

    It exists only while no household does, lives only in memory, and is printed to the log when it
    is made. Five wrong tries retire it and make a new one, so it cannot be guessed at.
    """

    MAX_WRONG = 5

    def __init__(self, emit: Callable[[str], None] | None = None) -> None:
        self._emit = emit or self._print
        self._code: str | None = None
        self._wrong = 0

    @staticmethod
    def _print(code: str) -> None:
        message = (
            "erelong has no household yet. To set it up, open the app in a browser and enter "
            f"this setup code: {code}"
        )
        log.warning(message)
        print(message, file=sys.stderr, flush=True)

    @property
    def active(self) -> bool:
        return self._code is not None

    def issue(self) -> None:
        self._code = _make_code(3, 4)
        self._wrong = 0
        self._emit(self._code)

    def retire(self) -> None:
        self._code = None
        self._wrong = 0

    def check(self, attempt: str) -> bool:
        """True if the code is right. A wrong try counts; the fifth one replaces the code."""
        if self._code is None:
            return False
        if hmac.compare_digest(normalize_code(attempt), normalize_code(self._code)):
            return True
        self._wrong += 1
        if self._wrong >= self.MAX_WRONG:
            self.issue()
        return False


class Throttle:
    """Counts recent failures per key; after ``limit`` in ``window`` seconds, asks to wait."""

    def __init__(
        self, limit: int, window: float, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.limit = limit
        self.window = window
        self._clock = clock
        self._failures: defaultdict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str) -> deque[float]:
        failures = self._failures[key]
        cutoff = self._clock() - self.window
        while failures and failures[0] <= cutoff:
            failures.popleft()
        if not failures:
            self._failures.pop(key, None)
            return deque()
        return failures

    def retry_after(self, key: str) -> int:
        """Seconds to wait before this key may try again; 0 if it may try now."""
        failures = self._prune(key)
        if len(failures) < self.limit:
            return 0
        return max(1, int(failures[0] + self.window - self._clock()) + 1)

    def fail(self, key: str) -> None:
        self._failures[key].append(self._clock())

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)
