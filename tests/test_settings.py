import pytest

from src.settings import Settings


def test_text_client_settings_fall_back_to_shared_openai_credentials(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "shared-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://api.example.com/v1")
    monkeypatch.delenv("TEXT_API_KEY", raising=False)
    monkeypatch.delenv("TEXT_BASE_URL", raising=False)
    monkeypatch.delenv("IMAGE_PROMPT_LANGUAGE", raising=False)

    settings = Settings.from_env()

    assert settings.text_api_key == "shared-key"
    assert settings.text_base_url == "https://api.example.com/v1"
    assert settings.text_model == "gpt-4o"
    assert settings.image_prompt_language == "zh"


def test_image_prompt_language_can_be_switched_to_english(monkeypatch):
    monkeypatch.setenv("IMAGE_PROMPT_LANGUAGE", "en")
    assert Settings.from_env().image_prompt_language == "en"


def test_invalid_image_prompt_language_is_rejected(monkeypatch):
    monkeypatch.setenv("IMAGE_PROMPT_LANGUAGE", "fr")
    with pytest.raises(ValueError, match="只支持 zh 或 en"):
        Settings.from_env()
