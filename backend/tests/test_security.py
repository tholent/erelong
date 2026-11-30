"""The small pieces the login code is built from."""

from hypothesis import given
from hypothesis import strategies as st

from erelong.models import name_key
from erelong.security import (
    SetupCode,
    Throttle,
    hash_password,
    new_join_code,
    normalize_code,
    token_hash,
    verify_password,
)


def test_a_password_hash_verifies_only_the_right_password() -> None:
    hashed = hash_password("a long enough one")
    assert verify_password("a long enough one", hashed)
    assert not verify_password("a long enough onf", hashed)
    assert hash_password("a long enough one") != hashed  # a fresh salt each time


def test_no_stored_hash_means_no_password_ever_matches() -> None:
    assert not verify_password("anything", None)
    assert not verify_password("", None)


def test_join_codes_use_only_unmistakable_characters() -> None:
    for _ in range(200):
        code = new_join_code()
        assert len(normalize_code(code)) == 16
        assert not set(code) & set("01ILO")


def test_codes_compare_without_case_dashes_or_spaces() -> None:
    assert normalize_code("ab-12 cd") == "AB12CD"


@given(st.text(max_size=50))
def test_hashing_a_token_is_stable_and_hides_it(token: str) -> None:
    assert token_hash(token) == token_hash(token)
    assert len(token_hash(token)) == 64


@given(st.text(max_size=60))
def test_name_keys_ignore_spacing_and_settle_after_one_pass(name: str) -> None:
    assert name_key(name) == name_key(f"  {' '.join(name.split())}\t")
    assert name_key(name_key(name)) == name_key(name)


def test_name_keys_ignore_case() -> None:
    assert name_key("  Quinn   LEE ") == name_key("quinn lee")


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@given(st.integers(min_value=1, max_value=20), st.integers(min_value=0, max_value=60))
def test_a_throttle_waits_after_the_limit_and_never_before(limit: int, extra: int) -> None:
    clock = Clock()
    throttle = Throttle(limit=limit, window=900, clock=clock)
    for tries in range(limit + extra):
        assert (throttle.retry_after("k") > 0) == (tries >= limit)
        throttle.fail("k")
        clock.now += 1


def test_the_wait_ends_and_other_keys_are_unaffected() -> None:
    clock = Clock()
    throttle = Throttle(limit=2, window=100, clock=clock)
    throttle.fail("a")
    throttle.fail("a")
    assert throttle.retry_after("a") > 0
    assert throttle.retry_after("b") == 0
    clock.now += 101
    assert throttle.retry_after("a") == 0


def test_a_reset_clears_the_count() -> None:
    throttle = Throttle(limit=1, window=100)
    throttle.fail("a")
    throttle.reset("a")
    assert throttle.retry_after("a") == 0


def test_the_setup_code_prints_once_and_only_when_asked() -> None:
    seen: list[str] = []
    code = SetupCode(emit=seen.append)
    assert not code.active
    assert not code.check("anything")
    code.issue()
    assert len(seen) == 1
    assert code.check(seen[0])
    code.retire()
    assert not code.check(seen[0])
