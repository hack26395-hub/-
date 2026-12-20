import csv
import io
import json
from typing import Any, Dict, List, Tuple


def _safe_int(val: Any, default: int = 0) -> int:
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


def parse_accounts_bytes(filename: str, raw: bytes) -> List[Dict[str, Any]]:
    name = (filename or "accounts.json").lower()
    text = raw.decode("utf-8", errors="replace").strip()
    if not text:
        return []

    accounts: List[Dict[str, Any]] = []
    seen_uids: set[str] = set()

    def add_acc(uid: str, lvl: int, matches: int, status: str, team_code: str = "", region: str = "") -> None:
        uid = uid.strip()
        if not uid or uid in seen_uids:
            return
        seen_uids.add(uid)
        accounts.append({
            "uid": uid,
            "level": max(1, lvl),
            "matches": max(0, matches),
            "status": status.strip() or "ready",
            "team_code": team_code.strip(),
            "region": region.strip(),
        })

    if name.endswith(".json"):
        data = json.loads(text)
        items = data if isinstance(data, list) else data.get("accounts", [])
        if not isinstance(items, list):
            raise ValueError("صيغة JSON يجب أن تكون قائمة حسابات أو كائن يحتوي على accounts.")
        for i, item in enumerate(items, start=1):
            if isinstance(item, dict):
                uid = str(item.get("uid") or item.get("id") or item.get("account_id") or f"acc_{i}")
                lvl = _safe_int(item.get("level", item.get("lvl", 1)), 1)
                matches = _safe_int(item.get("matches", item.get("matches_done", item.get("match_count", 0))), 0)
                status = str(item.get("status", item.get("state", "ready")))
                team_code = str(item.get("team_code", item.get("squad_code", "")))
                region = str(item.get("region", ""))
                add_acc(uid, lvl, matches, status, team_code, region)
            else:
                add_acc(str(item), 1, 0, "ready")
    elif name.endswith(".csv"):
        reader = csv.DictReader(io.StringIO(text))
        for i, row in enumerate(reader, start=1):
            uid = str(row.get("uid") or row.get("id") or f"acc_{i}")
            add_acc(
                uid=uid,
                lvl=_safe_int(row.get("level") or row.get("lvl"), 1),
                matches=_safe_int(row.get("matches") or row.get("matches_done"), 0),
                status=str(row.get("status") or "ready"),
                team_code=str(row.get("team_code") or ""),
                region=str(row.get("region") or ""),
            )
    else:
        for i, line in enumerate(text.splitlines(), start=1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split(":")]
            uid = parts[0] or f"acc_{i}"
            lvl = _safe_int(parts[1], 1) if len(parts) > 1 else 1
            matches = _safe_int(parts[2], 0) if len(parts) > 2 else 0
            status = parts[3] if len(parts) > 3 else "ready"
            add_acc(uid, lvl, matches, status)

    return accounts


def build_report(
    accounts: List[Dict[str, Any]],
    state: Dict[str, Any],
    target_level: int = 10,
    squad_size: int = 4,
) -> Tuple[str, List[str]]:
    total = len(accounts)
    levels_map = state.get("levels", {})
    matches_map = state.get("matches_done", {})
    status_map = state.get("status_map", {})

    reached: List[str] = []
    total_matches = 0
    level_sum = 0
    flagged = 0
    status_counts: Dict[str, int] = {}

    lines: List[str] = []
    for idx, acc in enumerate(accounts, start=1):
        uid = str(acc.get("uid"))
        lvl = _safe_int(levels_map.get(uid, acc.get("level", 1)), 1)
        m = _safe_int(matches_map.get(uid, acc.get("matches", 0)), 0)
        st = str(status_map.get(uid, acc.get("status", "ready")))
        sq = (idx - 1) // max(1, squad_size) + 1

        total_matches += m
        level_sum += lvl
        status_counts[st] = status_counts.get(st, 0) + 1

        if lvl >= target_level:
            reached.append(uid)
        if any(k in st.lower() for k in ("ban", "err", "lock", "fail", "suspend")):
            flagged += 1

        lines.append(f"• [SQ{sq:02d}] {uid} | Lvl {lvl} | Matches {m} | {st}")

    avg_lvl = round(level_sum / total, 2) if total else 0.0
    squads_count = (total + max(1, squad_size) - 1) // max(1, squad_size) if total else 0
    status_summary = ", ".join(f"{k}:{v}" for k, v in sorted(status_counts.items())) or "لا يوجد"

    summary = (
        f"📊 تقرير الحسابات الشامل\n"
        f"• العدد الكلي: {total} (ضمن {squads_count} سكواد × {squad_size})\n"
        f"• إجمالي الماتشات: {total_matches}\n"
        f"• متوسط الليفل: {avg_lvl}\n"
        f"• واصلين لفل {target_level}: {len(reached)}/{total}\n"
        f"• تنبيهات/حظر: {flagged}\n"
        f"• الحالات: {status_summary}\n"
        f"• حالة المراقبة: {'شغّالة' if state.get('running') else 'متوقفة'}"
    )
    return summary, lines


def build_squads_summary(accounts: List[Dict[str, Any]], state: Dict[str, Any], squad_size: int = 4) -> List[str]:
    levels_map = state.get("levels", {})
    matches_map = state.get("matches_done", {})
    codes_map = state.get("last_team_codes", {})

    chunks: List[str] = []
    for i in range(0, len(accounts), squad_size):
        sq_id = i // squad_size + 1
        squad = accounts[i : i + squad_size]
        code = codes_map.get(str(sq_id), "-")
        members = []
        for acc in squad:
            uid = str(acc.get("uid"))
            lvl = _safe_int(levels_map.get(uid, acc.get("level", 1)), 1)
            m = _safe_int(matches_map.get(uid, acc.get("matches", 0)), 0)
            members.append(f"{uid}(L{lvl}/M{m})")
        chunks.append(f"SQ{sq_id:02d} [{code}]: " + ", ".join(members))
    return chunks
    
