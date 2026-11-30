"""Passwords, tokens, the one-time setup code, and the login throttle.

Everything here is about the login code, which gets a second reading from an Opus 5.5 worker in M0
(bbq Q2). Nothing secret is stored in the clear: passwords are Argon2 hashes, session tokens and
join codes are stored as SHA-256 hashes of long random values.
"""

import hashlib
import hmac
import secrets
import sys
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable, Iterator
from contextlib import contextmanager

from pwdlib import PasswordHash

from erelong.problems import Problem

PASSWORD_MIN = 10
PASSWORD_MAX = 128

_hasher = PasswordHash.recommended()  # Argon2id
# Checked when the name is unknown, so a missing name costs the same time as a wrong password.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))


# Each Argon2 check holds about 64 MiB. Only a few run at once, so a burst of logins cannot use up
# a small server's memory; one that waits too long is told the server is busy.
_PASSWORD_WORK = threading.BoundedSemaphore(3)
_PASSWORD_WAIT = 10.0


@contextmanager
def _limited() -> Iterator[None]:
    if not _PASSWORD_WORK.acquire(timeout=_PASSWORD_WAIT):
        raise Problem(503, "busy", "The server is busy. Please try again in a moment.")
    try:
        yield
    finally:
        _PASSWORD_WORK.release()


def hash_password(password: str) -> str:
    with _limited():
        return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    with _limited():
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


FIRST_SETUP_MESSAGE = (
    "erelong has no household yet. To set it up, open the app in a browser and enter "
    "this setup code: {code}"
)
NEW_SETUP_MESSAGE = (
    "erelong printed a NEW setup code because ERELONG_NEW_SETUP_CODE is set. Whoever holds it can "
    "set a new password for an adult, once, within the hour. Remove ERELONG_NEW_SETUP_CODE after "
    "use, or every restart prints another. The new setup code is: {code}"
)


class SetupCode:
    """The code that proves a person can read the server's log (ADR-012).

    It lives only in memory and is printed to the log when it is made. The first one exists only
    while no household does; ADR-018 lets a flag at start make another, for an adult's new password.
    Wrong guesses are held against the address that made them, not against the code, so a stranger
    cannot use it up.
    """

    def __init__(
        self,
        emit: Callable[[str], None] | None = None,
        message: str = FIRST_SETUP_MESSAGE,
        lifetime: float | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._emit = emit or self._print
        self._message = message
        # None: it lasts until used (the first setup code). A number of seconds: it runs out, so a
        # code left in an old log is no use.
        self._lifetime = lifetime
        self._clock = clock
        self._expires: float | None = None
        self._lock = threading.Lock()
        self._code: str | None = None

    def _print(self, code: str) -> None:
        # Printed, not logged: it must reach `docker compose logs` whatever the logging setup.
        print(self._message.format(code=code), file=sys.stderr, flush=True)

    def _live(self) -> str | None:
        if self._code is None or (self._expires is not None and self._clock() >= self._expires):
            return None
        return self._code

    @property
    def active(self) -> bool:
        with self._lock:
            return self._live() is not None

    def issue(self) -> None:
        with self._lock:
            self._code = _make_code(3, 4)
            self._expires = None if self._lifetime is None else self._clock() + self._lifetime
        self._emit(self._code)

    def retire(self) -> None:
        with self._lock:
            self._code = None

    def check(self, attempt: str) -> bool:
        """True if the code is right (and has not run out)."""
        with self._lock:
            code = self._live()
            return code is not None and hmac.compare_digest(
                normalize_code(attempt), normalize_code(code)
            )

    def claim(self, attempt: str) -> str | None:
        """Takes the code if the attempt is right, in one step: of two requests with the same code,
        one gets it and the other finds it gone. Hand the result to ``reinstate`` if the work it
        was taken for fails before anything is done."""
        with self._lock:
            code = self._live()
            if code is None or not hmac.compare_digest(
                normalize_code(attempt), normalize_code(code)
            ):
                return None
            self._code = None
            return code

    def reinstate(self, code: str) -> None:
        with self._lock:
            if self._code is None:
                self._code = code


class Throttle:
    """Counts recent failures per key; after ``limit`` in ``window`` seconds, asks to wait.

    Safe to use from the server's worker threads. Keys that have gone quiet are swept, so a flood of
    one-off names cannot grow it without bound.
    """

    SWEEP_ABOVE = 10_000

    def __init__(
        self, limit: int, window: float, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.limit = limit
        self.window = window
        self._clock = clock
        self._failures: defaultdict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.RLock()

    def _prune(self, key: str) -> deque[float]:
        failures = self._failures.get(key)
        if failures is None:
            return deque()
        cutoff = self._clock() - self.window
        while failures and failures[0] <= cutoff:
            failures.popleft()
        if not failures:
            del self._failures[key]
            return deque()
        return failures

    def retry_after(self, key: str) -> int:
        """Seconds to wait before this key may try again; 0 if it may try now."""
        with self._lock:
            failures = self._prune(key)
            if len(failures) < self.limit:
                return 0
            return max(1, int(failures[0] + self.window - self._clock()) + 1)

    def fail(self, key: str) -> None:
        with self._lock:
            if len(self._failures) > self.SWEEP_ABOVE:
                for old in list(self._failures):
                    self._prune(old)
            self._failures[key].append(self._clock())

    def undo(self, key: str) -> None:
        """Take back the most recent failure for this key."""
        with self._lock:
            failures = self._failures.get(key)
            if failures:
                failures.pop()
                if not failures:
                    del self._failures[key]

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)

    def __len__(self) -> int:
        with self._lock:
            return len(self._failures)


_RESERVE = threading.Lock()


def reserve(limits: list[tuple[Throttle, str]]) -> int:
    """Count a try against every limit at once, before the slow password check starts, so a burst
    of simultaneous tries cannot all slip through. Returns the seconds to wait, or 0 if the try is
    allowed (and now counted). Hand the same list to ``release`` when the try turns out well."""
    with _RESERVE:
        wait = max(throttle.retry_after(key) for throttle, key in limits)
        if wait:
            return wait
        for throttle, key in limits:
            throttle.fail(key)
        return 0


def release(limits: list[tuple[Throttle, str]]) -> None:
    for throttle, key in limits:
        throttle.undo(key)


@contextmanager
def refund_if_busy(limits: list[tuple[Throttle, str]]) -> Iterator[None]:
    """A try the server was too busy to check is not the person's fault: take its count back."""
    try:
        yield
    except Problem as problem:
        if problem.status == 503:
            release(limits)
        raise
