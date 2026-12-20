import os
from dataclasses import dataclass


@dataclass
class Settings:
    bot_token: str = os.getenv(
        "TG_BOT_TOKEN",
        "9032348126:AAGedKngSVzWKAE4qpHJHy295CYsddeAOBg",
    )
    allowed_chat_id: int = int(os.getenv("TG_ALLOWED_CHAT_ID", "0"))

    data_dir: str = os.getenv("DATA_DIR", "data")
    accounts_file: str = os.getenv("ACCOUNTS_FILE", "data/accounts.json")
    state_file: str = os.getenv("STATE_FILE", "data/squad_state.json")

    total_accounts: int = int(os.getenv("TOTAL_ACCOUNTS", "100"))
    squad_size: int = int(os.getenv("SQUAD_SIZE", "4"))
    target_level: int = int(os.getenv("TARGET_LEVEL", "10"))

    # تأخير عشوائي + حدود أمان لتقليل الضغط
    login_jitter_min: float = 3.0
    login_jitter_max: float = 9.0
    squad_jitter_min: float = 12.0
    squad_jitter_max: float = 30.0
    match_jitter_min: float = 20.0
    match_jitter_max: float = 50.0
    max_concurrent_squads: int = 2
    max_retries_per_step: int = 3


SETTINGS = Settings()
