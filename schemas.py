from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, constr


class UserBase(BaseModel):
    username: constr(strip_whitespace=True, min_length=3, max_length=150)
    remarks: Optional[str] = None


class UserCreate(UserBase):
    password: constr(min_length=8, max_length=128) = Field(
        ..., description="Plain-text password that will be hashed before storing."
    )


class UserUpdate(BaseModel):
    remarks: Optional[str] = None
    password: Optional[constr(min_length=8, max_length=128)] = None


class UserRead(UserBase):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ContactCategoryBase(BaseModel):
    title: constr(strip_whitespace=True, min_length=1, max_length=255)
    description: Optional[str] = None


class ContactCategoryCreate(ContactCategoryBase):
    pass


class ContactCategoryUpdate(BaseModel):
    title: Optional[constr(strip_whitespace=True, min_length=1, max_length=255)] = None
    description: Optional[str] = None


class ContactCategoryRead(ContactCategoryBase):
    id: int

    model_config = ConfigDict(from_attributes=True)


class ContactBase(BaseModel):
    name: constr(strip_whitespace=True, min_length=1, max_length=255)
    phone: Optional[str] = None
    address: Optional[str] = None
    email: Optional[str] = None
    category_id: Optional[int] = Field(None, description="Category ID; can be null.")
    created_by: Optional[int] = Field(None, description="User ID of creator; can be null.")


class ContactCreate(ContactBase):
    pass


class ContactUpdate(BaseModel):
    name: Optional[constr(strip_whitespace=True, min_length=1, max_length=255)] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    email: Optional[str] = None
    category_id: Optional[int] = None


class ContactRead(ContactBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class HistoryBase(BaseModel):
    task: constr(strip_whitespace=True, min_length=1, max_length=255)
    status: Optional[str] = Field("pending", pattern="^(pending|in_progress|done|failed)$")
    contact_id: Optional[int] = None
    user_id: Optional[int] = None


class HistoryCreate(HistoryBase):
    pass


class HistoryRead(HistoryBase):
    id: int
    occurred_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SettingsRead(BaseModel):
    id: int
    api_url: HttpUrl
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str


class TokenData(BaseModel):
    username: Optional[str] = None


class SettingsUpdate(BaseModel):
    api_url: HttpUrl

