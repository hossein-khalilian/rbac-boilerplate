from pydantic import BaseModel


class Token(BaseModel):
    access_token: str
    token_type: str


class UserInfo(BaseModel):
    username: str
    payload: dict


class UserRegister(BaseModel):
    email: str
    message: str


