"""Settings, read from environment variables only.

There is deliberately no settings file: a file with keys in it is a file that can be
committed, copied or read by a tool.
"""

from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore", hide_input_in_errors=True)

    database_url: SecretStr
    secret_key: SecretStr = Field(min_length=32)

    tms_base_url: str
    tms_api_key: SecretStr = SecretStr("")

    eval_enabled: bool = False
    eval_deadline_seconds: float = Field(default=70, gt=0, le=300)

    llm_provider: Literal["none", "sarvam", "groq"] = "none"
    sarvam_api_key: SecretStr = SecretStr("")
    groq_api_key: SecretStr = SecretStr("")
