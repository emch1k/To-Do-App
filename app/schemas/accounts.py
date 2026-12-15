from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Name = Annotated[str, StringConstraints(
    strip_whitespace=True, min_length=1, max_length=80
)]
Password = Annotated[str, Field(min_length=8, max_length=128)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Credentials(Input):
    login: str = Field(pattern=r"^[a-zA-Z0-9_.-]{3,50}$")
    password: Password


class Registration(Credentials):
    first_name: Name
    last_name: Name


class ChangePassword(Input):
    old_password: Password
    new_password: Password


class Refresh(Input):
    refresh_token: str = Field(min_length=32, max_length=128)
