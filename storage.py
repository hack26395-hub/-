import json
import os
import threading
from typing import Any, Dict, List


class StateStore:
    def __init__(self, accounts_file: str, state_file: str) -> None:
        self.accounts_file = accounts_file
        self.state_file = state_file
        self._lock = threading.Lock()
        os.makedirs(os.path.dirname(accounts_file) or ".", exist_ok=True)
        os.makedirs(os.path.dirname(state_file) or ".", exist_ok=True)

    def load_accounts(self) -> List[Dict[str, Any]]:
        with self._lock:
            if not os.path.exists(self.accounts_file):
                return []
            with open(self.accounts_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, list) else []

    def save_accounts(self, accounts: List[Dict[str, Any]]) -> None:
        with self._lock:
            tmp = f"{self.accounts_file}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(accounts, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.accounts_file)

    def load_state(self) -> Dict[str, Any]:
        with self._lock:
            if not os.path.exists(self.state_file):
                return {
                    "running": False,
                    "notified_level10": [],
                    "levels": {},
                    "matches_done": {},
                    "status_map": {},
                    "last_team_codes": {},
                    "errors": 0,
                }
            with open(self.state_file, "r", encoding="utf-8") as f:
                return json.load(f)

    def save_state(self, state: Dict[str, Any]) -> None:
        with self._lock:
            tmp = f"{self.state_file}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(state, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.state_file)
            
