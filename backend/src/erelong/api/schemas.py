from datetime import datetime
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from erelong.models import Member
from erelong.security import PASSWORD_MAX, PASSWORD_MIN


def _plain_name(value: str) -> str:
    value = " ".join(value.split())
    if not value or any(not ch.isprintable() for ch in value):
        raise ValueError("a name needs at least one visible character and no control characters")
    return value


def _known_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError, OSError) as exc:
        raise ValueError("not a known time zone (use a name like Europe/Paris)") from exc
    return value


Name = Annotated[str, StringConstraints(max_length=100), AfterValidator(_plain_name)]
Timezone = Annotated[str, StringConstraints(max_length=64), AfterValidator(_known_timezone)]
NewPassword = Annotated[str, Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAX)]
# What a person types at login is only checked for size; the real check is the hash.
TypedPassword = Annotated[str, Field(min_length=1, max_length=256)]
Code = Annotated[str, Field(min_length=1, max_length=64)]


class HouseholdOut(BaseModel):
    id: str
    name: str


class MemberOut(BaseModel):
    id: str
    name: str
    role: Literal["adult", "member"]
    tz: str
    # True until the person has used their join code and chosen a password.
    pending: bool

    @classmethod
    def of(cls, member: Member) -> MemberOut:
        return cls(
            id=member.id,
            name=member.name,
            role=member.role,
            tz=member.tz,
            pending=member.password_hash is None,
        )


class MeOut(BaseModel):
    member: MemberOut
    household: HouseholdOut


class SetupStatus(BaseModel):
    needs_setup: bool


class SetupIn(BaseModel):
    code: Code
    household_name: Name
    name: Name
    password: NewPassword
    tz: Timezone = "UTC"


class LoginIn(BaseModel):
    name: Annotated[str, Field(min_length=1, max_length=100)]
    password: TypedPassword


class PasswordChangeIn(BaseModel):
    current_password: TypedPassword
    new_password: NewPassword


class PasswordResetIn(BaseModel):
    new_password: NewPassword


class RecoverIn(BaseModel):
    code: Code
    name: Name
    new_password: NewPassword


class NewMemberIn(BaseModel):
    name: Name
    role: Literal["adult", "member"] = "member"
    tz: Timezone = "UTC"


class JoinCodeOut(BaseModel):
    # Shown once: only a hash of it is kept.
    join_code: str
    join_code_expires_at: datetime


class NewMemberOut(JoinCodeOut):
    member: MemberOut


class PromoteIn(BaseModel):
    role: Literal["adult"]


class JoinIn(BaseModel):
    code: Code
    password: NewPassword


class FeaturesOut(BaseModel):
    features: dict[str, bool]


class HealthOut(BaseModel):
    status: Literal["ok"]
    version: str
    commit: str
