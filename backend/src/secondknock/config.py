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

    llm_provider: Literal["none", "sarvam", "groq", "clef"] = "none"
    sarvam_api_key: SecretStr = SecretStr("")
    groq_api_key: SecretStr = SecretStr("")
    cloudflare_account_id: str = ""
    cloudflare_api_token: SecretStr = SecretStr("")

    # From @BotFather. Without it nobody is offered Telegram.
    telegram_bot_token: SecretStr = SecretStr("")

    # Twilio's WhatsApp sandbox. Without all four of them nobody is offered WhatsApp.
    twilio_account_sid: str = ""
    twilio_auth_token: SecretStr = SecretStr("")
    twilio_whatsapp_number: str = ""
    # The two words after "join" that the sandbox wants to hear first.
    twilio_join_words: str = ""
    # The name people open. Twilio signs the address it calls, so we must know our own.
    site_address: str = ""

    # A failed attempt older than this is not messaged by itself. A CSV import still may.
    new_failure_hours: int = Field(default=24, ge=1, le=24 * 7)
    # One reminder after this much silence, and a person after the second.
    reminder_after_minutes: int = Field(default=30, ge=1)
    handover_after_minutes: int = Field(default=30, ge=1)

    # Texts, names and addresses are deleted after so many days without anything new.
    keep_customer_data_days: int = Field(default=90, ge=1, le=3650)

    # Scripted customers in the demo, always labelled as simulated.
    simulate_customers: bool = False
    simulated_per_day: int = Field(default=40, ge=0, le=200)
    # So many of them get a fresh failed delivery. The others answer one of the seeded ones.
    simulated_fresh_per_day: int = Field(default=4, ge=0, le=50)
