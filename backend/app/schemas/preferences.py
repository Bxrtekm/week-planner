from datetime import time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PreferencesWrite(BaseModel):
    weekday_start: time
    weekday_end: time
    weekend_start: time
    weekend_end: time
    break_minutes: int = Field(ge=0, le=120)

    @model_validator(mode="after")
    def check_ranges(self):
        if self.weekday_start >= self.weekday_end:
            raise ValueError(
                "Godziny nauki w dni robocze: początek musi być przed końcem"
            )
        if self.weekend_start >= self.weekend_end:
            raise ValueError("Godziny nauki w weekend: początek musi być przed końcem")
        return self


class PreferencesRead(PreferencesWrite):
    model_config = ConfigDict(from_attributes=True)


class ThemePreference(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    theme: Literal["light", "dark", "system"]
