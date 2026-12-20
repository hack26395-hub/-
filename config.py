import os
from dataclasses import dataclass


def _parse_allowed_ids(raw: str) -> set[int]:
    ids: set[int] = set()
    for part in (raw or "").split(","):
        part = part.strip()
        if part.lstrip("-").isdigit():
            ids.add(int(part))
    return ids or {8990830367}


@dataclass
class Settings:
    bot_token: str = os.getenv(
        "TG_BOT_TOKEN",
        "9032348126:AAGedKngSVzWKAE4qpHJHy295CYsddeAOBg",
    )
    allowed_chat_ids: set[int] = None  # يُضبط في __post_init__
    default_notify_chat_id: int = int(os.getenv("TG_ALLOWED_CHAT_ID", "8990830367"))

    data_dir: str = os.getenv("DATA_DIR", "data")
    accounts_file: str = os.getenv("ACCOUNTS_FILE", "data/accounts.json")
    state_file: str = os.getenv("STATE_FILE", "data/squad_state.json")

    total_accounts: int = int(os.getenv("TOTAL_ACCOUNTS", "100"))
    squad_size: int = int(os.getenv("SQUAD_SIZE", "4"))
    target_level: int = int(os.getenv("TARGET_LEVEL", "10"))

    # تأخير عشوائي (بالثواني) لتقليل الضغط
    login_jitter_min: float = float(os.getenv("LOGIN_JITTER_MIN", "3.0"))
    login_jitter_max: float = float(os.getenv("LOGIN_JITTER_MAX", "9.0"))
    squad_jitter_min: float = float(os.getenv("SQUAD_JITTER_MIN", "12.0"))
    squad_jitter_max: float = float(os.getenv("SQUAD_JITTER_MAX", "30.0"))
    match_jitter_min: float = float(os.getenv("MATCH_JITTER_MIN", "20.0"))
    match_jitter_max: float = float(os.getenv("MATCH_JITTER_MAX", "50.0"))

    max_concurrent_squads: int = int(os.getenv("MAX_CONCURRENT_SQUADS", "2"))
    max_retries_per_step: int = int(os.getenv("MAX_RETRIES_PER_STEP", "3"))
    max_message_chars: int = 3800

    def __post_init__(self) -> None:
        raw_ids = os.getenv("TG_ALLOWED_CHAT_IDS") or os.getenv("TG_ALLOWED_CHAT_ID", "8990830367")
        self.allowed_chat_ids = _parse_allowed_ids(raw_ids)


SETTINGS = Settings()
