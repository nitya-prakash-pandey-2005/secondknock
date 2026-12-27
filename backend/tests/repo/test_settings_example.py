"""The settings example must match the code and must never hold a real key."""

from pathlib import Path

from secondknock.config import Settings

EXAMPLE = Path(__file__).resolve().parents[3] / ".env.example"
MUST_BE_EMPTY = {
    "SECRET_KEY",
    "TMS_API_KEY",
    "SARVAM_API_KEY",
    "GROQ_API_KEY",
    "CLOUDFLARE_ACCOUNT_ID",
    "CLOUDFLARE_API_TOKEN",
    "TWILIO_ACCOUNT_SID",
    "TWILIO_AUTH_TOKEN",
}


def example_settings() -> dict[str, str]:
    lines = EXAMPLE.read_text("utf-8").splitlines()
    pairs = (line.split("=", 1) for line in lines if line and not line.startswith("#"))
    return {name: value for name, value in pairs}


def test_example_lists_exactly_the_settings_the_code_reads() -> None:
    assert set(example_settings()) == {name.upper() for name in Settings.model_fields}


def test_example_holds_no_keys() -> None:
    filled = {name for name, value in example_settings().items() if value}
    assert filled & MUST_BE_EMPTY == set()
