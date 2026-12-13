import os
from pathlib import Path

PORT = 47327
CHAT_MODEL = "~google/gemini-hydrogen-latest"
EMBED_MODEL = "google/gemini-embedding-2"


def embedding_model(settings):
    # 0.1 stored an empty string to opt out. Upgraded installations must index too.
    return settings.get("embed_model", "").strip() or EMBED_MODEL


def data_dir() -> Path:
    override = os.getenv("ROADSTART_HOME")
    if override:
        return Path(override).resolve()
    return Path(os.getenv("LOCALAPPDATA") or Path.home()) / "Roadstart"


def port() -> int:
    return int(os.getenv("ROADSTART_PORT", str(PORT)))


def base_url() -> str:
    return f"http://127.0.0.1:{port()}"


def api_key() -> str:
    if value := os.getenv("OPENROUTER_API_KEY"):
        return value
    import keyring

    return keyring.get_password("Roadstart/OpenRouter", str(data_dir())) or ""


def save_key(value: str) -> None:
    import keyring

    account = str(data_dir())
    if value:
        keyring.set_password("Roadstart/OpenRouter", account, value)
    elif keyring.get_password("Roadstart/OpenRouter", account):
        keyring.delete_password("Roadstart/OpenRouter", account)
