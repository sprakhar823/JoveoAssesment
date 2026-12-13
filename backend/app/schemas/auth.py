"""Pydantic schemas for user authentication and session management."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class SignUpRequest(BaseModel):
    """Payload to register a new Talent Market Scout user account."""

    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=200)
    password: str = Field(..., min_length=6, max_length=128)
    role_title: str | None = Field(default="Talent Acquisition Lead", max_length=120)

    @field_validator("name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Name must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def _clean_email(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if "@" not in cleaned or "." not in cleaned.split("@")[-1]:
            raise ValueError("Please enter a valid email address.")
        return cleaned


class LoginRequest(BaseModel):
    """Payload to sign in with an existing account."""

    email: str = Field(..., min_length=5, max_length=200)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _clean_email(cls, v: str) -> str:
        return v.strip().lower()


class UserProfile(BaseModel):
    """Safe public user profile returned to the frontend (never includes password hash)."""

    user_id: str
    name: str
    email: str
    role_title: str | None = None
    created_at: str


class AuthResponse(BaseModel):
    """Authentication response containing Bearer session token and user profile."""

    access_token: str
    token_type: str = "bearer"
    user: UserProfile
