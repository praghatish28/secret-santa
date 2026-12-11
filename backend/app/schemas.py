from datetime import date
from pydantic import BaseModel, Field, ConfigDict

class PartyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    event_date: date
    suggested_budget: float = Field(gt=0, le=10000000)
    currency: str = Field(default="INR", pattern=r"^[A-Z]{3}$")
    max_wishes: int = Field(default=5, ge=1, le=20)
    max_members: int | None = Field(default=None, ge=2, le=500)

class WishCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    product_url: str | None = Field(default=None, max_length=2048)
    estimated_price: float | None = Field(default=None, gt=0, le=10000000)
    priority: int = Field(default=3, ge=1, le=5)

class ProfileUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

class WishUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    product_url: str | None = Field(default=None, max_length=2048)
    estimated_price: float | None = Field(default=None, gt=0, le=10000000)
    priority: int | None = Field(default=None, ge=1, le=5)
    model_config = ConfigDict(extra="forbid")
