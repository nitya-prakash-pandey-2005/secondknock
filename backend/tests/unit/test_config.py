import pytest
from pydantic import ValidationError

from secondknock.config import Settings


@pytest.fixture(autouse=True)
def required_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://localhost/x")
    monkeypatch.setenv("SECRET_KEY", "k" * 32)
    monkeypatch.setenv("TMS_BASE_URL", "https://tms.example")


def load() -> Settings:
    return Settings()


def test_the_test_hooks_are_off_unless_asked_for() -> None:
    assert load().eval_enabled is False


def test_a_weak_secret_is_refused_without_being_printed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SECRET_KEY", "short-secret")
    with pytest.raises(ValidationError) as caught:
        load()
    assert "short-secret" not in str(caught.value)


def test_keys_do_not_appear_when_settings_are_printed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TMS_API_KEY", "canary-tms")
    monkeypatch.setenv("GROQ_API_KEY", "canary-groq")
    assert "canary" not in repr(load())
