import csv
import io
import json
from typing import Any, Dict, List, Tuple


def parse_accounts_bytes(filename: str, raw: bytes) -> List[Dict[str, Any]]:
    name = filename.lower()
    text = raw.decode("utf-8", errors="replace").strip()
    accounts: List[Dict[str, Any]] = []

    if name.endswith(".json"):
        data = json.loads(text)
        items = data if isinstance(data, list) else data.get("accounts", [])
        for i, item in enumerate(items, start=1):
            if isinstance(item, dict):
                uid = str(item.get("uid") or item.get("id") or f"acc_{i}")
                accounts.append({
                    "uid": uid,
                    "level": int(item.get("level", item.get("lvl", 1)) or 1),
                    "matches": int(item.get("matches", item.get("matches_done", 0)) or 0),
                    "status": str(item.get("status", "ready")),
                    "team_code": str(item.get("team_code", "")),
                    "raw": item,
                })
    elif name.endswith(".csv"):
        reader = csv.DictReader(io.StringIO(text))
        for i, row in enumerate(reader, start=1):
            uid = str(row.get("uid") or row.get("id") or f"acc_{i}")
            accounts.append({
                "uid": uid,
                "level": int(row.get("level") or 1),
                "matches": int(row.get("matches") or 0),
                "status": str(row.get("status") or "ready"),
                "team_code": str(row.get("team_code") or ""),
            })
    else:
        for i, line in enumerate(text.splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            parts = [p.strip() for p in line.split(":")]
            uid = parts[0]
            lvl = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 1
            matches = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
            accounts.append({"uid": uid, "level": lvl, "matches": matches, "status": "ready"})

    return accounts


def build_report(accounts: List[Dict[str, Any]], state: Dict[str, Any], target_level: int = 10) -> Tuple[str, List[str]]:
    total = len(accounts)
    levels_map = state.get("levels", {})
    matches_map = state.get("matches_done", {})
    status_map = state.get("status_map", {})

    reached: List[str] = []
    total_matches = 0
    level_sum = 0
    banned_or_err = 0

    lines: List[str] = []
    for acc in accounts:
        uid = str(acc.get("uid"))
        lvl = int(levels_map.get(uid, acc.get("level", 1)))
        m = int(matches_map.get(uid, acc.get("matches", 0)))
        st = str(status_map.get(uid, acc.get("status", "ready")))

        total_matches += m
        level_sum += lvl
        if lvl >= target_level:
            reached.append(uid)
        if any(k in st.lower() for k in ("ban", "err", "lock", "fail")):
            banned_or_err += 1

        lines.append(f"• {uid} | Lvl {lvl} | Matches {m} | {st}")

    avg_lvl = round(level_sum / total, 2) if total else 0.0
    summary = (
        f"📊 تقرير ملف الحسابات\n"
        f"• العدد الكلي: {total}\n"
        f"• مجموع الماتشات: {total_matches}\n"
        f"• متوسط الليفل: {avg_lvl}\n"
        f"• واصلين لفل {target_level}: {len(reached)}\n"
        f"• مشاكل/حظر مسجّل: {banned_or_err}"
    )
    return summary, lines
    
