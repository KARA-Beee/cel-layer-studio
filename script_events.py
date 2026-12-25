"""Phase 5 P0: Script-synchronized events, shared results, and state table export.

Data-only validator and evaluator:
- Does not execute expressions or external commands.
- Does not modify existing score.tsv or layout.json behavior.
- Exports deterministic events_timeline.tsv and state.json.
"""

from __future__ import annotations

import argparse
import bisect
import csv
import hashlib
import json
import math
import re
from fractions import Fraction
from pathlib import Path
from typing import Any

from score import load as load_score
from timing import frame_count, rate

ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,63}$")
PLACEHOLDER_RE = re.compile(r"\{([^{}]*)\}")
SUM_SORT_RE = re.compile(r"^sum:([A-Za-z][A-Za-z0-9_-]*)\+([A-Za-z][A-Za-z0-9_-]*)$")
SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")

MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_STR_LEN = 1000
MAX_ARRAY_LEN = 10000
MAX_GRID_CELLS = 10000
MIN_ATTR_INT = -100000
MAX_ATTR_INT = 100000
MIN_OFFSET_SEC = Fraction(-10)
MAX_OFFSET_SEC = Fraction(10)
FRAME_EPS = Fraction(1, 10**9)

ALLOWED_TOP_KEYS = frozenset(
    {
        "version",
        "score_sha256",
        "out_of_range",
        "utterances",
        "entities",
        "palettes",
        "tables",
        "groups",
        "events",
        "bindings",
    }
)
ALLOWED_UTTERANCE_KEYS = frozenset({"id", "row", "text", "alias"})
ALLOWED_ENTITY_KEYS = frozenset({"id", "kind", "label", "attrs"})
ALLOWED_ENTITY_KINDS = frozenset({"guest", "seat", "room", "lamp"})
ALLOWED_PALETTE_KEYS = frozenset({"id", "by", "attr", "value", "colors"})
ALLOWED_PALETTE_BY = frozenset({"entity", "attr", "result"})
ALLOWED_TABLE_KEYS = frozenset({"id", "op", "grid", "rows", "derive"})
ALLOWED_GRID_KEYS = frozenset({"rows", "cols", "id_template", "kind", "label_template"})
ALLOWED_GRID_AXIS_KEYS = frozenset({"attr", "from", "to"})
ALLOWED_DERIVE_KEYS = frozenset({"name", "calc", "attrs"})
ALLOWED_DERIVE_CALCS = frozenset({"sum"})
ALLOWED_GROUP_OPS = frozenset({"order", "map"})
ALLOWED_ORDER_KEYS = frozenset({"id", "op", "source", "sort", "events", "check_sort", "output"})
ALLOWED_SORT_KEYS = frozenset({"by", "direction"})
ALLOWED_MAP_KEYS = frozenset({"id", "op", "input", "rule", "k", "max_value", "output_field", "output"})
ALLOWED_MAP_RULES = frozenset({"odd_rooms", "identity", "shift"})
ALLOWED_EVENT_KEYS = frozenset(
    {"id", "utterance", "anchor", "occurrence", "field", "fraction", "offset", "override", "entity", "op"}
)
ALLOWED_EVENT_OPS = frozenset({"select", "mark", "trigger"})
ALLOWED_OVERRIDE_KEYS = frozenset({"seconds", "shift"})
ALLOWED_BINDING_KEYS = frozenset(
    {"id", "use", "from", "target", "palette", "template", "phase", "ranks", "utterance", "when", "reveal"}
)
ALLOWED_BINDING_USES = frozenset({"formula", "label", "marker", "destination", "lamp", "caption"})
ALLOWED_BINDING_PHASES = frozenset({"show", "preview", "move"})
ALLOWED_REVEAL_KEYS = frozenset({"utterance", "steps", "fractions", "every", "anchors"})
ALLOWED_WHEN_KEYS = frozenset({"rank", "event", "after", "shift", "fraction", "utterance", "offset", "override"})


class ScriptEventsError(ValueError):
    """Validation or evaluation error for script_events.json."""


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _ctx(prefix: str, utterance: str | None = None, event: str | None = None) -> str:
    parts = ["script_events:"]
    if utterance:
        parts.append(f"発話 {utterance}")
    if event:
        parts.append(f"event {event}")
    if prefix:
        parts.append(prefix)
    if len(parts) == 1:
        return "script_events:"
    return "script_events: " + " / ".join(parts[1:])


def _fail(msg: str, *, prefix: str = "", utterance: str | None = None, event: str | None = None) -> None:
    raise ScriptEventsError(f"{_ctx(prefix, utterance=utterance, event=event)}: {msg}")


def _check_keys(
    obj: Any,
    allowed: frozenset[str],
    *,
    prefix: str = "",
    utterance: str | None = None,
    event: str | None = None,
) -> dict[str, Any]:
    if not isinstance(obj, dict):
        _fail("オブジェクトである必要があります", prefix=prefix, utterance=utterance, event=event)
    extra = sorted(set(obj.keys()) - allowed)
    if extra:
        _fail(
            f"許可されていないキーがあります: {', '.join(extra)}",
            prefix=prefix,
            utterance=utterance,
            event=event,
        )
    return obj


def _check_id(
    value: Any,
    label: str,
    *,
    prefix: str = "",
    utterance: str | None = None,
    event: str | None = None,
) -> str:
    if not isinstance(value, str) or not ID_RE.match(value):
        _fail(
            f"{label} の形式が不正です（^[A-Za-z][A-Za-z0-9_-]{{0,63}}$）: {value!r}",
            prefix=prefix,
            utterance=utterance,
            event=event,
        )
    return value


def _check_str(
    value: Any,
    label: str,
    *,
    allow_empty: bool = False,
    prefix: str = "",
    utterance: str | None = None,
    event: str | None = None,
) -> str:
    if not isinstance(value, str):
        _fail(f"{label} は文字列である必要があります", prefix=prefix, utterance=utterance, event=event)
    if not allow_empty and not value:
        _fail(f"{label} は空にできません", prefix=prefix, utterance=utterance, event=event)
    if len(value) > MAX_STR_LEN:
        _fail(f"{label} が長すぎます（上限 {MAX_STR_LEN} 文字）", prefix=prefix, utterance=utterance, event=event)
    return value


def _check_list(
    value: Any,
    label: str,
    *,
    prefix: str = "",
    utterance: str | None = None,
    event: str | None = None,
) -> list[Any]:
    if not isinstance(value, list):
        _fail(f"{label} は配列である必要があります", prefix=prefix, utterance=utterance, event=event)
    if len(value) > MAX_ARRAY_LEN:
        _fail(f"{label} の件数が上限（{MAX_ARRAY_LEN}）を超えています", prefix=prefix, utterance=utterance, event=event)
    return value


def _parse_rational(
    value: Any,
    label: str,
    *,
    prefix: str = "",
    utterance: str | None = None,
    event: str | None = None,
) -> Fraction:
    if isinstance(value, bool):
        _fail(f"{label} に真偽値は使えません", prefix=prefix, utterance=utterance, event=event)
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            _fail(f"{label} は有限の数値である必要があります", prefix=prefix, utterance=utterance, event=event)
        return Fraction(str(value))
    if isinstance(value, str):
        s = value.strip()
        if not s or len(s) > 64:
            _fail(f"{label} の分数・数値文字列が不正です: {value!r}", prefix=prefix, utterance=utterance, event=event)
        try:
            return Fraction(s)
        except (ValueError, ZeroDivisionError):
            _fail(f"{label} を数値または分数として解釈できません: {value!r}", prefix=prefix, utterance=utterance, event=event)
    _fail(f"{label} は数値または分数文字列である必要があります", prefix=prefix, utterance=utterance, event=event)


def _render_template(
    template: str,
    values: dict[str, Any],
    allowed_fields: set[str],
    *,
    prefix: str = "",
) -> str:
    # Ensure no stray single braces exist outside valid placeholders.
    stripped = PLACEHOLDER_RE.sub("", template)
    if "{" in stripped or "}" in stripped:
        _fail(f"テンプレートの波括弧が不正です: {template!r}", prefix=prefix)

    def repl(match: re.Match[str]) -> str:
        name = match.group(1)
        if not ID_RE.match(name) or name not in allowed_fields:
            _fail(
                f"テンプレートに許可されていない差し込み名があります: {name!r}",
                prefix=prefix,
            )
        if name not in values:
            _fail(f"テンプレートの差し込み値が見つかりません: {name!r}", prefix=prefix)
        return str(values[name])

    return PLACEHOLDER_RE.sub(repl, template)


def to_frame(t30: Fraction, fps: Fraction) -> int:
    """First output frame at or after t30 (30fps rational coordinate)."""
    return math.ceil(t30 * fps / 30 - FRAME_EPS)


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _resolve_safe_path(base_dir: Path, rel_path: str, *, prefix: str = "") -> Path:
    base = base_dir.resolve()
    target = (base / rel_path).resolve()
    if not target.is_relative_to(base):
        _fail(f"ファイル参照が作品フォルダの外を指しています: {rel_path!r}", prefix=prefix)
    return target


def _match_utterances(
    utterances_spec: list[dict[str, Any]],
    score_rows: list[dict[str, str]],
    beats: Any,
    expected_sha256: str | None,
    actual_sha256: str,
) -> tuple[dict[str, dict[str, Any]], bool]:
    """Match utterance IDs to 1-based rows of score.tsv."""
    n_score = len(score_rows)
    seen_ids: set[str] = set()
    parsed: list[dict[str, Any]] = []
    for idx, item in enumerate(utterances_spec):
        obj = _check_keys(item, ALLOWED_UTTERANCE_KEYS, prefix=f"utterances[{idx}]")
        uid = _check_id(obj.get("id"), "utterance.id", prefix=f"utterances[{idx}]")
        if uid in seen_ids:
            _fail(f"発話 ID が重複しています: {uid}", utterance=uid)
        seen_ids.add(uid)
        text = _check_str(obj.get("text"), "utterance.text", utterance=uid)
        row = obj.get("row")
        if row is not None:
            if not _is_int(row) or row < 1:
                _fail(f"row は1以上の整数である必要があります: {row!r}", utterance=uid)
        alias = obj.get("alias")
        if alias is not None:
            _check_str(alias, "utterance.alias", utterance=uid)
        parsed.append({"id": uid, "row": row, "text": text, "alias": alias})

    # 1. Explicit row match only while score_sha256 matches.
    if expected_sha256 is not None and expected_sha256.lower() == actual_sha256.lower():
        if all(u["row"] is not None for u in parsed):
            used_rows: set[int] = set()
            matched: dict[str, dict[str, Any]] = {}
            for u in parsed:
                r = u["row"]
                if r > n_score:
                    _fail(f"row {r} が score.tsv の行数（{n_score}）を超えています", utterance=u["id"])
                if r in used_rows:
                    _fail(f"row {r} が複数の発話 ID に割り当てられています", utterance=u["id"])
                used_rows.add(r)
                matched[u["id"]] = _build_utterance_entry(u, r, score_rows[r - 1], beats)
            return matched, False

    # 2. Content-based rematch using order-preserving LCS.
    m = len(parsed)
    candidates: list[list[int]] = []
    for u in parsed:
        cands = [r for r in range(1, n_score + 1) if score_rows[r - 1]["text"] == u["text"]]
        candidates.append(cands)

    # Check missing texts first.
    missing = [parsed[i]["id"] for i in range(m) if not candidates[i]]
    if missing:
        details = ", ".join(f"{uid}（候補なし）" for uid in missing)
        _fail(f"score.tsv に一致する本文が見つかりません: {details}", prefix="utterances")

    # Count strictly increasing full matches (order-preserving LCS of length m).
    # dp_count[i][j] = number of strictly increasing matches for parsed[i:] using score rows >= j (1-based).
    dp_count = [[0] * (n_score + 2) for _ in range(m + 1)]
    for j in range(1, n_score + 2):
        dp_count[m][j] = 1
    for i in range(m - 1, -1, -1):
        cand_set = set(candidates[i])
        for j in range(n_score, 0, -1):
            total = dp_count[i][j + 1]
            if j in cand_set:
                total += dp_count[i + 1][j + 1]
            dp_count[i][j] = min(total, 2)  # Cap at 2 (0 = none, 1 = unique, 2 = ambiguous)

    total_order_preserving = dp_count[0][1]
    if total_order_preserving == 1:
        matched = {}
        cur_j = 1
        for i in range(m):
            cand_set = set(candidates[i])
            chosen = None
            for j in range(cur_j, n_score + 1):
                if j in cand_set and dp_count[i + 1][j + 1] >= 1:
                    chosen = j
                    break
            assert chosen is not None
            matched[parsed[i]["id"]] = _build_utterance_entry(
                parsed[i], chosen, score_rows[chosen - 1], beats
            )
            cur_j = chosen + 1
        return matched, True

    if total_order_preserving > 1:
        # Identify which utterances have multiple valid positions in order-preserving matches.
        ambiguous_msgs: list[str] = []
        # Compute prefix reachability for exact valid candidates.
        pref = [[False] * (n_score + 2) for _ in range(m + 1)]
        for j in range(0, n_score + 1):
            pref[0][j] = True
        for i in range(1, m + 1):
            cand_set = set(candidates[i - 1])
            seen_prev = False
            for j in range(1, n_score + 1):
                if j in cand_set and pref[i - 1][j - 1]:
                    seen_prev = True
                pref[i][j] = seen_prev
        for i in range(m):
            valid_rows = [
                j
                for j in candidates[i]
                if pref[i][j - 1] and dp_count[i + 1][j + 1] >= 1
            ]
            if len(valid_rows) > 1:
                ambiguous_msgs.append(f"{parsed[i]['id']}（候補行: {valid_rows}）")
        if not ambiguous_msgs:
            ambiguous_msgs = [
                f"{parsed[i]['id']}（候補行: {candidates[i]}）"
                for i in range(m)
                if len(candidates[i]) > 1
            ]
        _fail(
            f"同じ本文の発話が複数あり対応を一意に決められません: {', '.join(ambiguous_msgs)}",
            prefix="utterances",
        )

    # total_order_preserving == 0: rows may have been reordered.
    # Allow unique 1-to-1 match only if every utterance has exactly 1 candidate and no collisions.
    if all(len(c) == 1 for c in candidates):
        chosen_rows = [c[0] for c in candidates]
        if len(set(chosen_rows)) == len(chosen_rows):
            matched = {}
            for i, r in enumerate(chosen_rows):
                matched[parsed[i]["id"]] = _build_utterance_entry(
                    parsed[i], r, score_rows[r - 1], beats
                )
            return matched, True

    ambiguous_msgs = [
        f"{parsed[i]['id']}（候補行: {candidates[i]}）" for i in range(m)
    ]
    _fail(
        f"発話の再対応を一意に決められません: {', '.join(ambiguous_msgs)}",
        prefix="utterances",
    )


def _build_utterance_entry(
    spec: dict[str, Any], row_num: int, score_row: dict[str, str], beats: Any
) -> dict[str, Any]:
    s_u = int(beats[row_num - 1])
    e_u = int(beats[row_num])
    return {
        "id": spec["id"],
        "row": row_num,
        "start_30": s_u,
        "end_30": e_u,
        "start_seconds": float(Fraction(s_u, 30)),
        "end_seconds": float(Fraction(e_u, 30)),
        "text": score_row["text"],
        "reading": score_row["reading"],
        "alias": spec["alias"],
    }


def _find_anchor_positions(haystack: str, needle: str) -> list[int]:
    positions: list[int] = []
    start = 0
    while True:
        idx = haystack.find(needle, start)
        if idx == -1:
            break
        positions.append(idx)
        start = idx + 1
    return positions


def _resolve_event_timing(
    spec: dict[str, Any],
    utterances: dict[str, dict[str, Any]],
    fps: Fraction,
    out_of_range: str,
    warnings: list[str],
    word_timings: dict[tuple[str, str, int], Fraction] | None,
    *,
    default_utterance: str | None = None,
    event_id: str | None = None,
    prefix: str = "",
) -> dict[str, Any]:
    uid = spec.get("utterance", default_utterance)
    if not isinstance(uid, str) or uid not in utterances:
        _fail(f"参照先の発話 ID が存在しません: {uid!r}", prefix=prefix, event=event_id)
    u = utterances[uid]
    s_u = Fraction(u["start_30"])
    e_u = Fraction(u["end_30"])

    if "op" in spec:
        op_val = spec["op"]
        if not isinstance(op_val, str) or op_val not in ALLOWED_EVENT_OPS:
            _fail(
                f'未知の操作 "{op_val}" は使えません',
                prefix=prefix,
                utterance=uid,
                event=event_id,
            )

    field = spec.get("field", "text")
    if field not in ("text", "reading"):
        _fail(
            f'field は "text" または "reading" のみ指定できます: {field!r}',
            prefix=prefix,
            utterance=uid,
            event=event_id,
        )

    anchor = spec.get("anchor")
    occurrence = spec.get("occurrence")
    if occurrence is not None:
        if not _is_int(occurrence) or occurrence < 1:
            _fail(
                f"occurrence は1以上の整数である必要があります: {occurrence!r}",
                prefix=prefix,
                utterance=uid,
                event=event_id,
            )

    if anchor is not None:
        anchor = _check_str(anchor, "anchor", prefix=prefix, utterance=uid, event=event_id)
        positions = _find_anchor_positions(u[field], anchor)
        if not positions:
            _fail(
                f'語句アンカー "{anchor}" が {field} に見つかりません',
                prefix=prefix,
                utterance=uid,
                event=event_id,
            )
        if len(positions) > 1 and occurrence is None:
            _fail(
                f'語句アンカー "{anchor}" が複数回出現するため occurrence を指定してください（候補位置: {positions}）',
                prefix=prefix,
                utterance=uid,
                event=event_id,
            )
        occ = occurrence if occurrence is not None else 1
        if occ > len(positions):
            _fail(
                f'語句アンカー "{anchor}" の出現回数（{len(positions)}）を超える occurrence={occ} が指定されました',
                prefix=prefix,
                utterance=uid,
                event=event_id,
            )
    else:
        occ = 1

    offset = Fraction(0)
    if "offset" in spec and spec["offset"] is not None:
        offset = _parse_rational(spec["offset"], "offset", prefix=prefix, utterance=uid, event=event_id)
        if offset < MIN_OFFSET_SEC or offset > MAX_OFFSET_SEC:
            _fail(
                f"offset は -10〜10 秒の範囲で指定してください: {offset}",
                prefix=prefix,
                utterance=uid,
                event=event_id,
            )

    override = spec.get("override")
    override_seconds: Fraction | None = None
    override_shift: Fraction | None = None
    if override is not None:
        ov = _check_keys(override, ALLOWED_OVERRIDE_KEYS, prefix=prefix, utterance=uid, event=event_id)
        has_sec = "seconds" in ov
        has_shift = "shift" in ov
        if has_sec and has_shift:
            _fail(
                "override の seconds と shift は同時に指定できません",
                prefix=prefix,
                utterance=uid,
                event=event_id,
            )
        if not has_sec and not has_shift:
            _fail(
                "override には seconds または shift のいずれかを指定してください",
                prefix=prefix,
                utterance=uid,
                event=event_id,
            )
        if has_sec:
            override_seconds = _parse_rational(
                ov["seconds"], "override.seconds", prefix=prefix, utterance=uid, event=event_id
            )
            if override_seconds < 0:
                _fail(
                    f"override.seconds は 0 以上である必要があります: {override_seconds}",
                    prefix=prefix,
                    utterance=uid,
                    event=event_id,
                )
        if has_shift:
            override_shift = _parse_rational(
                ov["shift"], "override.shift", prefix=prefix, utterance=uid, event=event_id
            )
            if override_shift < MIN_OFFSET_SEC or override_shift > MAX_OFFSET_SEC:
                _fail(
                    f"override.shift は -10〜10 秒の範囲で指定してください: {override_shift}",
                    prefix=prefix,
                    utterance=uid,
                    event=event_id,
                )

    # Priority: 1. override.seconds, 2. word_timings, 3. fraction, 4. start
    if override_seconds is not None:
        t30 = override_seconds * 30
        source = "override"
    else:
        wt_key = (uid, anchor, occ) if anchor is not None else None
        if wt_key is not None and word_timings is not None and wt_key in word_timings:
            t30 = word_timings[wt_key] + offset * 30
            source = "word"
        elif "fraction" in spec and spec["fraction"] is not None:
            frac = _parse_rational(
                spec["fraction"], "fraction", prefix=prefix, utterance=uid, event=event_id
            )
            if frac < 0 or frac >= 1:
                _fail(
                    f"fraction は 0 以上 1 未満である必要があります: {frac}",
                    prefix=prefix,
                    utterance=uid,
                    event=event_id,
                )
            t30 = s_u + frac * (e_u - s_u) + offset * 30
            source = "fraction"
        else:
            t30 = s_u + offset * 30
            source = "start"
            if anchor is not None:
                warnings.append(
                    f"{_ctx(prefix, utterance=uid, event=event_id)}: "
                    f'語句アンカー "{anchor}" の時刻指定がないため発話開始に仮配置しました'
                )

        if override_shift is not None:
            t30 = t30 + override_shift * 30
            source = "override"

    # Range check within utterance [s_u, e_u) unless absolute override.seconds was explicitly set.
    if override_seconds is None and (t30 < s_u or t30 >= e_u):
        if out_of_range == "clamp":
            warnings.append(
                f"{_ctx(prefix, utterance=uid, event=event_id)}: "
                f"時刻 {float(t30 / 30):.3f}秒 が発話範囲外のため範囲内に収めました"
            )
            if t30 < s_u:
                t30 = s_u
            else:
                t30 = e_u - Fraction(1, 1000)
        else:
            _fail(
                f"計算結果の時刻（{float(t30 / 30):.3f}秒）が発話の範囲（{float(s_u / 30):.3f}〜{float(e_u / 30):.3f}秒）の外です",
                prefix=prefix,
                utterance=uid,
                event=event_id,
            )

    return {
        "id": event_id,
        "utterance": uid,
        "anchor": anchor or "",
        "source": source,
        "t30": t30,
        "seconds": float(t30 / 30),
        "frame_30": to_frame(t30, Fraction(30)),
        "frame_fps": to_frame(t30, fps),
    }


def _parse_entities(entities_spec: list[Any]) -> dict[str, dict[str, Any]]:
    entities: dict[str, dict[str, Any]] = {}
    for idx, item in enumerate(entities_spec):
        obj = _check_keys(item, ALLOWED_ENTITY_KEYS, prefix=f"entities[{idx}]")
        eid = _check_id(obj.get("id"), "entity.id", prefix=f"entities[{idx}]")
        if eid in entities:
            _fail(f"エンティティ ID が重複しています: {eid}", prefix=f"entities[{idx}]")
        kind = obj.get("kind")
        if kind not in ALLOWED_ENTITY_KINDS:
            _fail(
                f"許可されていないエンティティ種別です: {kind!r}",
                prefix=f"entities[{idx}]",
            )
        label = _check_str(obj.get("label"), "entity.label", prefix=f"entities[{idx}]")
        attrs_raw = obj.get("attrs", {})
        if not isinstance(attrs_raw, dict):
            _fail("attrs はオブジェクトである必要があります", prefix=f"entities[{idx}]")
        attrs: dict[str, int | str] = {}
        for k, v in attrs_raw.items():
            _check_id(k, "attr名", prefix=f"entities[{idx}]")
            if _is_int(v):
                if v < MIN_ATTR_INT or v > MAX_ATTR_INT:
                    _fail(f"属性 {k} の値が範囲外です: {v}", prefix=f"entities[{idx}]")
                attrs[k] = v
            elif isinstance(v, str):
                attrs[k] = _check_str(v, f"attrs.{k}", allow_empty=True, prefix=f"entities[{idx}]")
            else:
                _fail(f"属性 {k} は整数または文字列である必要があります", prefix=f"entities[{idx}]")
        entities[eid] = {"id": eid, "kind": kind, "label": label, "attrs": attrs}
    return entities


def _parse_palettes(palettes_spec: list[Any]) -> dict[str, dict[str, Any]]:
    palettes: dict[str, dict[str, Any]] = {}
    for idx, item in enumerate(palettes_spec):
        obj = _check_keys(item, ALLOWED_PALETTE_KEYS, prefix=f"palettes[{idx}]")
        pid = _check_id(obj.get("id"), "palette.id", prefix=f"palettes[{idx}]")
        if pid in palettes:
            _fail(f"パレット ID が重複しています: {pid}", prefix=f"palettes[{idx}]")
        by = obj.get("by")
        if by not in ALLOWED_PALETTE_BY:
            _fail(f"許可されていないパレット基準 by です: {by!r}", prefix=f"palettes[{idx}]")
        attr = obj.get("attr")
        value = obj.get("value")
        if by == "attr":
            _check_id(attr, "palette.attr", prefix=f"palettes[{idx}]")
            if value is not None:
                _fail('by: "attr" では value を指定できません', prefix=f"palettes[{idx}]")
        elif by == "result":
            _check_id(value, "palette.value", prefix=f"palettes[{idx}]")
            if attr is not None:
                _fail('by: "result" では attr を指定できません', prefix=f"palettes[{idx}]")
        else:
            if attr is not None or value is not None:
                _fail('by: "entity" では attr / value を指定できません', prefix=f"palettes[{idx}]")
        colors_raw = obj.get("colors")
        if not isinstance(colors_raw, dict):
            _fail("palette.colors はオブジェクトである必要があります", prefix=f"palettes[{idx}]")
        colors: dict[str, str] = {}
        for ck, cv in colors_raw.items():
            _check_str(ck, "palette.colors key", prefix=f"palettes[{idx}]")
            _check_str(cv, "palette.colors value", prefix=f"palettes[{idx}]")
            colors[ck] = cv
        palettes[pid] = {"id": pid, "by": by, "attr": attr, "value": value, "colors": colors}
    return palettes


def _parse_tables(
    tables_spec: list[Any], entities: dict[str, dict[str, Any]]
) -> dict[str, list[dict[str, Any]]]:
    tables: dict[str, list[dict[str, Any]]] = {}
    for idx, item in enumerate(tables_spec):
        obj = _check_keys(item, ALLOWED_TABLE_KEYS, prefix=f"tables[{idx}]")
        tid = _check_id(obj.get("id"), "table.id", prefix=f"tables[{idx}]")
        if tid in tables:
            _fail(f"表 ID が重複しています: {tid}", prefix=f"table {tid}")
        op = obj.get("op")
        if op != "table":
            _fail(f'未知の操作 "{op}" は使えません', prefix=f"table {tid}")

        has_grid = "grid" in obj and obj["grid"] is not None
        has_rows = "rows" in obj and obj["rows"] is not None
        if has_grid == has_rows:
            _fail("table には grid または rows のどちらか一方を指定してください", prefix=f"table {tid}")

        rows_out: list[dict[str, Any]] = []
        seen_entities: set[str] = set()

        if has_grid:
            grid = _check_keys(obj["grid"], ALLOWED_GRID_KEYS, prefix=f"table {tid}.grid")
            r_axis = _check_keys(grid.get("rows"), ALLOWED_GRID_AXIS_KEYS, prefix=f"table {tid}.grid.rows")
            c_axis = _check_keys(grid.get("cols"), ALLOWED_GRID_AXIS_KEYS, prefix=f"table {tid}.grid.cols")
            r_attr = _check_id(r_axis.get("attr"), "grid.rows.attr", prefix=f"table {tid}")
            c_attr = _check_id(c_axis.get("attr"), "grid.cols.attr", prefix=f"table {tid}")
            if r_attr == c_attr:
                _fail("grid の rows.attr と cols.attr は別の名前にしてください", prefix=f"table {tid}")
            r_from, r_to = r_axis.get("from"), r_axis.get("to")
            c_from, c_to = c_axis.get("from"), c_axis.get("to")
            if not all(_is_int(x) for x in (r_from, r_to, c_from, c_to)):
                _fail("grid の from / to は整数である必要があります", prefix=f"table {tid}")
            if r_from > r_to or c_from > c_to:
                _fail("grid の from は to 以下である必要があります", prefix=f"table {tid}")
            cell_count = (r_to - r_from + 1) * (c_to - c_from + 1)
            if cell_count > MAX_GRID_CELLS:
                _fail(f"grid のセル数が上限（{MAX_GRID_CELLS}）を超えています", prefix=f"table {tid}")
            id_template = _check_str(grid.get("id_template"), "grid.id_template", prefix=f"table {tid}")
            kind = grid.get("kind", "guest")
            if kind not in ALLOWED_ENTITY_KINDS:
                _fail(f"許可されていないエンティティ種別です: {kind!r}", prefix=f"table {tid}")
            label_template = grid.get("label_template")
            if label_template is not None:
                _check_str(label_template, "grid.label_template", prefix=f"table {tid}")
            allowed_placeholders = {r_attr, c_attr}

            for rv in range(r_from, r_to + 1):
                for cv in range(c_from, c_to + 1):
                    attr_vals = {r_attr: rv, c_attr: cv}
                    eid = _render_template(
                        id_template, attr_vals, allowed_placeholders, prefix=f"table {tid}"
                    )
                    _check_id(eid, "生成されたエンティティ ID", prefix=f"table {tid}")
                    if eid in seen_entities:
                        _fail(f"表内でエンティティ ID が重複しています: {eid}", prefix=f"table {tid}")
                    seen_entities.add(eid)
                    if eid not in entities:
                        label = (
                            _render_template(
                                label_template, attr_vals, allowed_placeholders, prefix=f"table {tid}"
                            )
                            if label_template is not None
                            else eid
                        )
                        entities[eid] = {"id": eid, "kind": kind, "label": label, "attrs": dict(attr_vals)}
                    row_entry: dict[str, Any] = {"entity": eid, **attr_vals}
                    rows_out.append(row_entry)
        else:
            raw_rows = _check_list(obj["rows"], "table.rows", prefix=f"table {tid}")
            for r_idx, r_item in enumerate(raw_rows):
                if isinstance(r_item, str):
                    eid = _check_id(r_item, "entity", prefix=f"table {tid}.rows[{r_idx}]")
                    if eid not in entities:
                        _fail(f"存在しないエンティティ ID です: {eid}", prefix=f"table {tid}.rows[{r_idx}]")
                    row_entry = {"entity": eid, **entities[eid]["attrs"]}
                elif isinstance(r_item, dict):
                    if "entity" not in r_item:
                        _fail("table.rows の各要素には entity が必要です", prefix=f"table {tid}.rows[{r_idx}]")
                    eid = _check_id(r_item["entity"], "entity", prefix=f"table {tid}.rows[{r_idx}]")
                    if eid not in entities:
                        _fail(f"存在しないエンティティ ID です: {eid}", prefix=f"table {tid}.rows[{r_idx}]")
                    row_entry = {"entity": eid, **entities[eid]["attrs"]}
                    for k, v in r_item.items():
                        if k == "entity":
                            continue
                        _check_id(k, "row attr", prefix=f"table {tid}.rows[{r_idx}]")
                        if _is_int(v) or isinstance(v, str):
                            row_entry[k] = v
                        else:
                            _fail(f"属性 {k} の型が不正です", prefix=f"table {tid}.rows[{r_idx}]")
                else:
                    _fail("table.rows の要素は文字列またはオブジェクトである必要があります", prefix=f"table {tid}.rows[{r_idx}]")
                if eid in seen_entities:
                    _fail(f"表内でエンティティ ID が重複しています: {eid}", prefix=f"table {tid}")
                seen_entities.add(eid)
                rows_out.append(row_entry)

        # Derived values (P0: sum of 2 integer attributes)
        derive_spec = obj.get("derive", [])
        if derive_spec:
            derive_list = _check_list(derive_spec, "table.derive", prefix=f"table {tid}")
            for d_idx, d_item in enumerate(derive_list):
                d_obj = _check_keys(d_item, ALLOWED_DERIVE_KEYS, prefix=f"table {tid}.derive[{d_idx}]")
                d_name = _check_id(d_obj.get("name"), "derive.name", prefix=f"table {tid}")
                d_calc = d_obj.get("calc")
                if d_calc not in ALLOWED_DERIVE_CALCS:
                    _fail(f'許可されていない派生計算 "{d_calc}" です', prefix=f"table {tid}")
                d_attrs = _check_list(d_obj.get("attrs"), "derive.attrs", prefix=f"table {tid}")
                if len(d_attrs) != 2:
                    _fail("sum の attrs は2つ指定してください", prefix=f"table {tid}")
                a1 = _check_id(d_attrs[0], "derive.attrs[0]", prefix=f"table {tid}")
                a2 = _check_id(d_attrs[1], "derive.attrs[1]", prefix=f"table {tid}")
                for row_entry in rows_out:
                    if a1 not in row_entry or a2 not in row_entry:
                        _fail(f"派生値 {d_name} の属性が見つかりません: {a1}, {a2}", prefix=f"table {tid}")
                    v1, v2 = row_entry[a1], row_entry[a2]
                    if not (_is_int(v1) and _is_int(v2)):
                        _fail(f"sum の対象属性は整数である必要があります: {a1}, {a2}", prefix=f"table {tid}")
                    row_entry[d_name] = v1 + v2

        tables[tid] = rows_out
    return tables


def _eval_sort_key(row: dict[str, Any], key_expr: str, *, prefix: str) -> int | str:
    m = SUM_SORT_RE.match(key_expr)
    if m:
        a1, a2 = m.group(1), m.group(2)
        if a1 not in row or a2 not in row:
            _fail(f"並べ替えキーの属性が見つかりません: {key_expr}", prefix=prefix)
        v1, v2 = row[a1], row[a2]
        if not (_is_int(v1) and _is_int(v2)):
            _fail(f"sum 並べ替えキーの属性は整数である必要があります: {key_expr}", prefix=prefix)
        return v1 + v2
    if key_expr not in row:
        _fail(f"並べ替えキーが見つかりません: {key_expr}", prefix=prefix)
    val = row[key_expr]
    if not (_is_int(val) or isinstance(val, str)):
        _fail(f"並べ替えキーの型が不正です: {key_expr}", prefix=prefix)
    return val


def _apply_sort(
    source_rows: list[dict[str, Any]], sort_spec: list[Any], *, prefix: str
) -> list[dict[str, Any]]:
    rules = _check_list(sort_spec, "sort", prefix=prefix)
    if not rules:
        _fail("sort には1つ以上のキーを指定してください", prefix=prefix)
    parsed_rules: list[tuple[str, bool]] = []
    for idx, rule in enumerate(rules):
        r_obj = _check_keys(rule, ALLOWED_SORT_KEYS, prefix=f"{prefix}.sort[{idx}]")
        by = _check_str(r_obj.get("by"), "sort.by", prefix=f"{prefix}.sort[{idx}]")
        direction = r_obj.get("direction", "asc")
        if direction not in ("asc", "desc"):
            _fail(f'direction は "asc" または "desc" です: {direction!r}', prefix=f"{prefix}.sort[{idx}]")
        parsed_rules.append((by, direction == "desc"))

    ordered = [dict(r) for r in source_rows]
    # Stable multi-key sort from least significant to most significant key.
    for by, reverse in reversed(parsed_rules):
        ordered.sort(key=lambda r, k=by: _eval_sort_key(r, k, prefix=prefix), reverse=reverse)
    return ordered


def _parse_groups(
    groups_spec: list[Any],
    tables: dict[str, list[dict[str, Any]]],
    named_events: dict[str, dict[str, Any]],
    warnings: list[str],
) -> dict[str, list[dict[str, Any]]]:
    # Topological evaluation with cycle detection.
    group_by_output: dict[str, dict[str, Any]] = {}
    group_order: list[dict[str, Any]] = []
    seen_group_ids: set[str] = set()

    for idx, item in enumerate(groups_spec):
        if not isinstance(item, dict):
            _fail("group はオブジェクトである必要があります", prefix=f"groups[{idx}]")
        gid = _check_id(item.get("id"), "group.id", prefix=f"groups[{idx}]")
        if gid in seen_group_ids:
            _fail(f"group ID が重複しています: {gid}", prefix=f"group {gid}")
        seen_group_ids.add(gid)
        op = item.get("op")
        if op not in ALLOWED_GROUP_OPS:
            _fail(f'未知の操作 "{op}" は使えません', prefix=f"group {gid}")
        if op == "order":
            _check_keys(item, ALLOWED_ORDER_KEYS, prefix=f"group {gid}")
        else:
            _check_keys(item, ALLOWED_MAP_KEYS, prefix=f"group {gid}")
        out_name = _check_id(item.get("output"), "group.output", prefix=f"group {gid}")
        if out_name in group_by_output:
            _fail(f"出力結果名が重複しています: {out_name}", prefix=f"group {gid}")
        group_by_output[out_name] = item
        group_order.append(item)

    results: dict[str, list[dict[str, Any]]] = {}
    visiting: set[str] = set()

    def eval_group(item: dict[str, Any]) -> list[dict[str, Any]]:
        out_name = item["output"]
        if out_name in results:
            return results[out_name]
        if out_name in visiting:
            _fail(f"結果の循環参照を検出しました: {out_name}", prefix=f"group {item['id']}")
        visiting.add(out_name)

        gid = item["id"]
        op = item["op"]
        if op == "order":
            source_id = _check_id(item.get("source"), "order.source", prefix=f"group {gid}")
            if source_id not in tables:
                _fail(f"参照先の表が存在しません: {source_id}", prefix=f"group {gid}")
            source_rows = tables[source_id]
            has_sort = "sort" in item and item["sort"] is not None
            has_events = "events" in item and item["events"] is not None
            if has_sort and has_events:
                _fail("order で sort と events は同時に指定できません", prefix=f"group {gid}")
            if not has_sort and not has_events:
                _fail("order には sort または events を指定してください", prefix=f"group {gid}")

            if has_sort:
                ordered_rows = _apply_sort(source_rows, item["sort"], prefix=f"group {gid}")
            else:
                ev_ids = _check_list(item["events"], "order.events", prefix=f"group {gid}")
                if not ev_ids:
                    _fail("order.events には1つ以上のイベント ID を指定してください", prefix=f"group {gid}")
                by_entity = {r["entity"]: r for r in source_rows}
                seen_selected: set[str] = set()
                ordered_rows = []
                for ev_id in ev_ids:
                    if not isinstance(ev_id, str) or ev_id not in named_events:
                        _fail(f"参照先のイベントが存在しません: {ev_id!r}", prefix=f"group {gid}")
                    ev = named_events[ev_id]
                    eid = ev.get("entity")
                    if not eid or eid not in by_entity:
                        _fail(
                            f"イベント {ev_id} の対象エンティティが表 {source_id} に存在しません: {eid!r}",
                            prefix=f"group {gid}",
                            utterance=ev["utterance"],
                            event=ev_id,
                        )
                    if eid in seen_selected:
                        _fail(
                            f"同じ対象が二重選択されています: {eid}",
                            prefix=f"group {gid}",
                            utterance=ev["utterance"],
                            event=ev_id,
                        )
                    seen_selected.add(eid)
                    ordered_rows.append(dict(by_entity[eid]))

                if "check_sort" in item and item["check_sort"] is not None:
                    expected_rows = _apply_sort(source_rows, item["check_sort"], prefix=f"group {gid}")
                    expected_entities = [r["entity"] for r in expected_rows[: len(ordered_rows)]]
                    actual_entities = [r["entity"] for r in ordered_rows]
                    if actual_entities != expected_entities:
                        warnings.append(
                            f"script_events: group {gid}: 選択イベントの順番（{actual_entities}）が "
                            f"規則による順番（{expected_entities}）と一致しません"
                        )

            out_rows = []
            for rank, r in enumerate(ordered_rows, 1):
                entry = {"rank": rank, **r}
                out_rows.append(entry)
            results[out_name] = out_rows

        elif op == "map":
            in_name = _check_id(item.get("input"), "map.input", prefix=f"group {gid}")
            if in_name not in group_by_output:
                _fail(f"参照先の結果が存在しません: {in_name}", prefix=f"group {gid}")
            in_rows = eval_group(group_by_output[in_name])
            rule = item.get("rule")
            if rule not in ALLOWED_MAP_RULES:
                _fail(f'許可されていない変換 "{rule}" は使えません', prefix=f"group {gid}")
            output_field = item.get("output_field", "room")
            _check_id(output_field, "map.output_field", prefix=f"group {gid}")

            k_param = item.get("k")
            if rule == "shift":
                if not _is_int(k_param):
                    _fail("shift 変換には整数のパラメータ k が必要です", prefix=f"group {gid}")
                if k_param < MIN_ATTR_INT or k_param > MAX_ATTR_INT:
                    _fail(f"shift のパラメータ k が範囲外です: {k_param}", prefix=f"group {gid}")
            elif k_param is not None:
                _fail(f'変換 "{rule}" ではパラメータ k を指定できません', prefix=f"group {gid}")

            max_value = item.get("max_value")
            if max_value is not None:
                if not _is_int(max_value) or max_value < 1:
                    _fail(f"max_value は1以上の整数である必要があります: {max_value!r}", prefix=f"group {gid}")

            out_rows = []
            seen_mapped: set[int] = set()
            for r in in_rows:
                rank = r.get("rank")
                if not _is_int(rank) or rank < 1:
                    _fail(f"rank は1以上の整数である必要があります: {rank!r}", prefix=f"group {gid}")
                if rule == "odd_rooms":
                    mapped = 2 * rank - 1
                elif rule == "identity":
                    mapped = rank
                else:  # shift
                    mapped = rank + k_param
                if mapped < 1 or (max_value is not None and mapped > max_value):
                    _fail(f"変換結果 {mapped} が値域外です（rank={rank}）", prefix=f"group {gid}")
                if mapped in seen_mapped:
                    _fail(f"対応先が重複しています: {mapped}", prefix=f"group {gid}")
                seen_mapped.add(mapped)
                entry = dict(r)
                entry[output_field] = mapped
                out_rows.append(entry)
            results[out_name] = out_rows

        visiting.remove(out_name)
        return results[out_name]

    for item in group_order:
        eval_group(item)
    return results


def _resolve_color(
    palette: dict[str, Any] | None,
    row: dict[str, Any],
    entities: dict[str, dict[str, Any]],
) -> str | None:
    if palette is None:
        return None
    by = palette["by"]
    if by == "entity":
        key = str(row["entity"])
    elif by == "attr":
        ent = entities.get(row["entity"])
        if ent is None or palette["attr"] not in ent["attrs"]:
            return None
        key = str(ent["attrs"][palette["attr"]])
    else:  # result
        if palette["value"] not in row:
            return None
        key = str(row[palette["value"]])
    return palette["colors"].get(key)


def _resolve_when_timing(
    when_obj: dict[str, Any],
    *,
    default_utterance: str | None,
    utterances: dict[str, dict[str, Any]],
    named_events: dict[str, dict[str, Any]],
    fps: Fraction,
    out_of_range: str,
    warnings: list[str],
    word_timings: dict[tuple[str, str, int], Fraction] | None,
    event_id: str,
    prefix: str,
) -> dict[str, Any]:
    _check_keys(when_obj, ALLOWED_WHEN_KEYS, prefix=prefix)
    has_event = "event" in when_obj
    has_after = "after" in when_obj
    has_fraction = "fraction" in when_obj
    modes = int(has_event) + int(has_after) + int(has_fraction)
    if modes != 1:
        _fail("when には event / after / fraction のいずれか1つを指定してください", prefix=prefix)

    if has_event:
        ref = when_obj["event"]
        if not isinstance(ref, str) or ref not in named_events:
            _fail(f"when.event の参照先が存在しません: {ref!r}", prefix=prefix)
        base = named_events[ref]
        return {
            "id": event_id,
            "utterance": base["utterance"],
            "anchor": base["anchor"],
            "source": base["source"],
            "t30": base["t30"],
            "seconds": base["seconds"],
            "frame_30": base["frame_30"],
            "frame_fps": base["frame_fps"],
        }

    if has_after:
        ref = when_obj["after"]
        if not isinstance(ref, str) or ref not in named_events:
            _fail(f"when.after の参照先が存在しません: {ref!r}", prefix=prefix)
        if "shift" not in when_obj:
            _fail("when.after には shift（秒）が必要です", prefix=prefix)
        shift = _parse_rational(when_obj["shift"], "when.shift", prefix=prefix)
        if shift < MIN_OFFSET_SEC or shift > MAX_OFFSET_SEC:
            _fail(f"when.shift は -10〜10 秒の範囲で指定してください: {shift}", prefix=prefix)
        base = named_events[ref]
        t30 = base["t30"] + shift * 30
        if t30 < 0:
            _fail(f"when.after の結果が負の時刻になりました: {float(t30 / 30):.3f}秒", prefix=prefix)
        return {
            "id": event_id,
            "utterance": base["utterance"],
            "anchor": base["anchor"],
            "source": base["source"],
            "t30": t30,
            "seconds": float(t30 / 30),
            "frame_30": to_frame(t30, Fraction(30)),
            "frame_fps": to_frame(t30, fps),
        }

    # has_fraction
    ev_spec = {
        "utterance": when_obj.get("utterance", default_utterance),
        "fraction": when_obj["fraction"],
    }
    if "offset" in when_obj:
        ev_spec["offset"] = when_obj["offset"]
    if "override" in when_obj:
        ev_spec["override"] = when_obj["override"]
    return _resolve_event_timing(
        ev_spec,
        utterances,
        fps,
        out_of_range,
        warnings,
        word_timings,
        default_utterance=default_utterance,
        event_id=event_id,
        prefix=prefix,
    )


def evaluate(
    data: dict[str, Any],
    score_path: Path,
    fps: Fraction = Fraction(30),
    *,
    word_timings: dict[tuple[str, str, int], Fraction] | None = None,
) -> dict[str, Any]:
    """Validate and evaluate script_events data against score.tsv at output fps."""
    top = _check_keys(data, ALLOWED_TOP_KEYS)
    if not _is_int(top.get("version")) or top["version"] != 1:
        _fail(f"version は 1 のみ対応しています: {top.get('version')!r}")

    out_of_range = top.get("out_of_range", "error")
    if out_of_range not in ("error", "clamp"):
        _fail(f'out_of_range は "error" または "clamp" です: {out_of_range!r}')

    expected_sha = top.get("score_sha256")
    if expected_sha is not None:
        if not isinstance(expected_sha, str) or not SHA256_RE.match(expected_sha):
            _fail(f"score_sha256 の形式が不正です: {expected_sha!r}")

    score_file = Path(score_path)
    actual_sha = file_sha256(score_file)
    beats, score_rows = load_score(score_file)

    utterances_spec = _check_list(top.get("utterances"), "utterances")
    if not utterances_spec:
        _fail("utterances には1つ以上の発話を指定してください")
    utterances, score_rematched = _match_utterances(
        utterances_spec, score_rows, beats, expected_sha, actual_sha
    )

    warnings: list[str] = []
    entities = _parse_entities(_check_list(top.get("entities", []), "entities"))
    palettes = _parse_palettes(_check_list(top.get("palettes", []), "palettes"))
    tables = _parse_tables(_check_list(top.get("tables", []), "tables"), entities)

    # Top-level named events
    named_events: dict[str, dict[str, Any]] = {}
    timeline_events: list[dict[str, Any]] = []
    for idx, ev_item in enumerate(_check_list(top.get("events", []), "events")):
        if not isinstance(ev_item, dict):
            _fail("event はオブジェクトである必要があります", prefix=f"events[{idx}]")
        ev_id = _check_id(ev_item.get("id"), "event.id", prefix=f"events[{idx}]")
        if ev_id in named_events:
            _fail(f"イベント ID が重複しています: {ev_id}", event=ev_id)
        _check_keys(ev_item, ALLOWED_EVENT_KEYS, prefix=f"events[{idx}]", utterance=ev_item.get("utterance"), event=ev_id)
        resolved = _resolve_event_timing(
            ev_item,
            utterances,
            fps,
            out_of_range,
            warnings,
            word_timings,
            event_id=ev_id,
            prefix=f"events[{idx}]",
        )
        if "entity" in ev_item:
            eid = _check_id(ev_item["entity"], "event.entity", utterance=resolved["utterance"], event=ev_id)
            if eid not in entities:
                _fail(f"存在しないエンティティ ID です: {eid}", utterance=resolved["utterance"], event=ev_id)
            resolved["entity"] = eid
        named_events[ev_id] = resolved
        timeline_events.append(dict(resolved))

    # Shared results (order, map)
    results = _parse_groups(
        _check_list(top.get("groups", []), "groups"),
        tables,
        named_events,
        warnings,
    )

    # Bindings
    resolved_bindings: list[dict[str, Any]] = []
    seen_binding_ids: set[str] = set()
    for idx, b_item in enumerate(_check_list(top.get("bindings", []), "bindings")):
        b_obj = _check_keys(b_item, ALLOWED_BINDING_KEYS, prefix=f"bindings[{idx}]")
        bid = _check_id(b_obj.get("id"), "binding.id", prefix=f"bindings[{idx}]")
        if bid in seen_binding_ids:
            _fail(f"binding ID が重複しています: {bid}", prefix=f"binding {bid}")
        seen_binding_ids.add(bid)

        use = b_obj.get("use")
        if use not in ALLOWED_BINDING_USES:
            _fail(f'許可されていない binding.use です: "{use}"', prefix=f"binding {bid}")
        from_name = _check_id(b_obj.get("from"), "binding.from", prefix=f"binding {bid}")
        if from_name not in results:
            _fail(f"参照先の結果が存在しません: {from_name}", prefix=f"binding {bid}")
        result_rows = results[from_name]

        palette = None
        if "palette" in b_obj and b_obj["palette"] is not None:
            pid = _check_id(b_obj["palette"], "binding.palette", prefix=f"binding {bid}")
            if pid not in palettes:
                _fail(f"参照先のパレットが存在しません: {pid}", prefix=f"binding {bid}")
            palette = palettes[pid]

        phase = b_obj.get("phase")
        if phase is not None and phase not in ALLOWED_BINDING_PHASES:
            _fail(f'許可されていない phase です: "{phase}"', prefix=f"binding {bid}")

        target = b_obj.get("target")
        if target is not None:
            _check_str(target, "binding.target", prefix=f"binding {bid}")

        template = b_obj.get("template")
        if template is not None:
            _check_str(template, "binding.template", prefix=f"binding {bid}")

        default_uid = b_obj.get("utterance")
        if default_uid is not None and default_uid not in utterances:
            _fail(f"参照先の発話 ID が存在しません: {default_uid!r}", prefix=f"binding {bid}")

        # Optional ranks filter [min_rank, max_rank]
        rank_filter: tuple[int, int] | None = None
        if "ranks" in b_obj and b_obj["ranks"] is not None:
            r_spec = _check_list(b_obj["ranks"], "binding.ranks", prefix=f"binding {bid}")
            if len(r_spec) != 2 or not (_is_int(r_spec[0]) and _is_int(r_spec[1])) or r_spec[0] < 1 or r_spec[0] > r_spec[1]:
                _fail(f"binding.ranks は [開始rank, 終了rank] の整数配列である必要があります: {r_spec!r}", prefix=f"binding {bid}")
            rank_filter = (r_spec[0], r_spec[1])

        by_rank = {r["rank"]: r for r in result_rows}
        selected_rows = [
            r for r in result_rows
            if rank_filter is None or (rank_filter[0] <= r["rank"] <= rank_filter[1])
        ]

        # Build per-item timing from reveal or when or utterance start
        item_timings: dict[int, dict[str, Any]] = {}
        if "reveal" in b_obj and b_obj["reveal"] is not None:
            if "when" in b_obj and b_obj["when"] is not None:
                _fail("reveal と when は同時に指定できません", prefix=f"binding {bid}")
            reveal_list = _check_list(b_obj["reveal"], "binding.reveal", prefix=f"binding {bid}")
            for seg_idx, seg_raw in enumerate(reveal_list):
                seg = _check_keys(seg_raw, ALLOWED_REVEAL_KEYS, prefix=f"binding {bid}.reveal[{seg_idx}]")
                seg_uid = seg.get("utterance")
                if not isinstance(seg_uid, str) or seg_uid not in utterances:
                    _fail(f"参照先の発話 ID が存在しません: {seg_uid!r}", prefix=f"binding {bid}.reveal[{seg_idx}]")
                steps = _check_list(seg.get("steps"), "reveal.steps", prefix=f"binding {bid}.reveal[{seg_idx}]")
                if len(steps) != 2 or not (_is_int(steps[0]) and _is_int(steps[1])) or steps[0] < 1 or steps[0] > steps[1]:
                    _fail(f"reveal.steps が不正です: {steps!r}", prefix=f"binding {bid}.reveal[{seg_idx}]")
                r_start, r_end = steps[0], steps[1]
                count = r_end - r_start + 1

                has_fracs = "fractions" in seg
                has_every = "every" in seg
                has_anchors = "anchors" in seg
                if int(has_fracs) + int(has_every) + int(has_anchors) != 1:
                    _fail(
                        "reveal には fractions / every / anchors のいずれか1つを指定してください",
                        prefix=f"binding {bid}.reveal[{seg_idx}]",
                        utterance=seg_uid,
                    )

                if has_fracs:
                    fracs = _check_list(seg["fractions"], "reveal.fractions", prefix=f"binding {bid}.reveal[{seg_idx}]")
                    if len(fracs) != count:
                        _fail(
                            f"reveal.fractions の件数（{len(fracs)}）が steps の件数（{count}）と一致しません",
                            prefix=f"binding {bid}.reveal[{seg_idx}]",
                            utterance=seg_uid,
                        )
                    step_specs = [{"fraction": f} for f in fracs]
                elif has_every:
                    step_frac = _parse_rational(
                        seg["every"], "reveal.every", prefix=f"binding {bid}.reveal[{seg_idx}]", utterance=seg_uid
                    )
                    if step_frac <= 0 or step_frac >= 1:
                        _fail(
                            f"reveal.every は 0 より大きく 1 未満である必要があります: {step_frac}",
                            prefix=f"binding {bid}.reveal[{seg_idx}]",
                            utterance=seg_uid,
                        )
                    step_specs = [{"fraction": step_frac * i} for i in range(count)]
                else:
                    anchors_list = _check_list(seg["anchors"], "reveal.anchors", prefix=f"binding {bid}.reveal[{seg_idx}]")
                    if len(anchors_list) != count:
                        _fail(
                            f"reveal.anchors の件数（{len(anchors_list)}）が steps の件数（{count}）と一致しません",
                            prefix=f"binding {bid}.reveal[{seg_idx}]",
                            utterance=seg_uid,
                        )
                    step_specs = []
                    for a_idx, a_item in enumerate(anchors_list):
                        a_obj = _check_keys(
                            a_item,
                            ALLOWED_EVENT_KEYS,
                            prefix=f"binding {bid}.reveal[{seg_idx}].anchors[{a_idx}]",
                            utterance=seg_uid,
                        )
                        step_specs.append(a_obj)

                for offset_i, rank in enumerate(range(r_start, r_end + 1)):
                    if rank not in by_rank:
                        _fail(
                            f"reveal の rank {rank} が結果 {from_name} に存在しません",
                            prefix=f"binding {bid}",
                            utterance=seg_uid,
                        )
                    if rank in item_timings:
                        _fail(f"reveal で rank {rank} が重複しています", prefix=f"binding {bid}", utterance=seg_uid)
                    ev_spec = dict(step_specs[offset_i])
                    ev_id = ev_spec.get("id") or f"{bid}-r{rank}"
                    resolved = _resolve_event_timing(
                        ev_spec,
                        utterances,
                        fps,
                        out_of_range,
                        warnings,
                        word_timings,
                        default_utterance=seg_uid,
                        event_id=ev_id,
                        prefix=f"binding {bid}",
                    )
                    resolved["binding"] = bid
                    resolved["rank"] = rank
                    resolved["entity"] = by_rank[rank]["entity"]
                    if phase is not None:
                        resolved["phase"] = phase
                    item_timings[rank] = resolved
                    timeline_events.append(resolved)

            selected_rows = [by_rank[rk] for rk in sorted(item_timings.keys())]

        elif "when" in b_obj and b_obj["when"] is not None:
            when_spec = b_obj["when"]
            if isinstance(when_spec, dict):
                ev_id = f"{bid}-when"
                resolved = _resolve_when_timing(
                    when_spec,
                    default_utterance=default_uid,
                    utterances=utterances,
                    named_events=named_events,
                    fps=fps,
                    out_of_range=out_of_range,
                    warnings=warnings,
                    word_timings=word_timings,
                    event_id=ev_id,
                    prefix=f"binding {bid}.when",
                )
                resolved["binding"] = bid
                if phase is not None:
                    resolved["phase"] = phase
                timeline_events.append(resolved)
                for r in selected_rows:
                    item_timings[r["rank"]] = resolved
            elif isinstance(when_spec, list):
                when_list = _check_list(when_spec, "binding.when", prefix=f"binding {bid}")
                for w_idx, w_item in enumerate(when_list):
                    if not isinstance(w_item, dict) or "rank" not in w_item:
                        _fail("when 配列の各要素には rank が必要です", prefix=f"binding {bid}.when[{w_idx}]")
                    rk = w_item["rank"]
                    if not _is_int(rk) or rk not in by_rank:
                        _fail(f"when の rank が結果 {from_name} に存在しません: {rk!r}", prefix=f"binding {bid}.when[{w_idx}]")
                    ev_id = f"{bid}-r{rk}"
                    resolved = _resolve_when_timing(
                        w_item,
                        default_utterance=default_uid,
                        utterances=utterances,
                        named_events=named_events,
                        fps=fps,
                        out_of_range=out_of_range,
                        warnings=warnings,
                        word_timings=word_timings,
                        event_id=ev_id,
                        prefix=f"binding {bid}.when[{w_idx}]",
                    )
                    resolved["binding"] = bid
                    resolved["rank"] = rk
                    resolved["entity"] = by_rank[rk]["entity"]
                    if phase is not None:
                        resolved["phase"] = phase
                    item_timings[rk] = resolved
                    timeline_events.append(resolved)
                selected_rows = [r for r in selected_rows if r["rank"] in item_timings]
            else:
                _fail("binding.when はオブジェクトまたは配列である必要があります", prefix=f"binding {bid}")

        elif default_uid is not None:
            ev_id = f"{bid}-start"
            resolved = _resolve_event_timing(
                {"utterance": default_uid, "fraction": 0},
                utterances,
                fps,
                out_of_range,
                warnings,
                word_timings,
                event_id=ev_id,
                prefix=f"binding {bid}",
            )
            resolved["binding"] = bid
            if phase is not None:
                resolved["phase"] = phase
            timeline_events.append(resolved)
            for r in selected_rows:
                item_timings[r["rank"]] = resolved

        items_out: list[dict[str, Any]] = []
        for r in selected_rows:
            rk = r["rank"]
            ent = entities.get(r["entity"], {})
            color = _resolve_color(palette, r, entities)
            text_val = None
            if template is not None:
                allowed_fields = set(r.keys()) | set(ent.get("attrs", {}).keys()) | {"label"}
                merged = {**ent.get("attrs", {}), **r, "label": ent.get("label", "")}
                text_val = _render_template(template, merged, allowed_fields, prefix=f"binding {bid}")
            t_info = item_timings.get(rk)
            item_entry: dict[str, Any] = {
                "rank": rk,
                "entity": r["entity"],
                "values": {k: v for k, v in r.items() if k not in ("rank", "entity")},
            }
            if color is not None:
                item_entry["color"] = color
            if text_val is not None:
                item_entry["text"] = text_val
            if t_info is not None:
                item_entry["event_id"] = t_info["id"]
                item_entry["utterance"] = t_info["utterance"]
                item_entry["source"] = t_info["source"]
                item_entry["t30"] = str(t_info["t30"])
                item_entry["seconds"] = round(t_info["seconds"], 6)
                item_entry["frame_30"] = t_info["frame_30"]
                item_entry["frame_fps"] = t_info["frame_fps"]
            items_out.append(item_entry)

        b_out: dict[str, Any] = {
            "id": bid,
            "use": use,
            "from": from_name,
            "items": items_out,
        }
        if target is not None:
            b_out["target"] = target
        if palette is not None:
            b_out["palette"] = palette["id"]
        if phase is not None:
            b_out["phase"] = phase
        resolved_bindings.append(b_out)

    # Sort timeline events deterministically
    timeline_events.sort(key=lambda e: (e["t30"], e["id"]))
    events_json = [
        {
            "id": e["id"],
            "utterance": e["utterance"],
            "anchor": e["anchor"],
            "source": e["source"],
            "t30": str(e["t30"]),
            "seconds": round(e["seconds"], 6),
            "frame_30": e["frame_30"],
            "frame_fps": e["frame_fps"],
            **({k: e[k] for k in ("binding", "rank", "entity", "phase") if k in e}),
        }
        for e in timeline_events
    ]

    # Build deterministic transition table keyed by frame_fps
    change_frames = sorted({0, *(e["frame_fps"] for e in events_json)})
    transitions: list[dict[str, Any]] = []
    for f_idx in change_frames:
        completed = [e["id"] for e in events_json if e["frame_fps"] <= f_idx]
        b_states: dict[str, list[dict[str, Any]]] = {}
        for b in resolved_bindings:
            active_items = [
                it for it in b["items"] if "frame_fps" not in it or it["frame_fps"] <= f_idx
            ]
            b_states[b["id"]] = [
                {
                    "rank": it["rank"],
                    "entity": it["entity"],
                    **({"color": it["color"]} if "color" in it else {}),
                    **({"text": it["text"]} if "text" in it else {}),
                    **({"values": it["values"]} if it["values"] else {}),
                }
                for it in active_items
            ]
        transitions.append(
            {
                "frame_fps": f_idx,
                "seconds": round(float(Fraction(f_idx) / fps), 6),
                "completed_events": completed,
                "bindings": b_states,
            }
        )

    return {
        "version": 1,
        "fps": str(fps),
        "total_frames_fps": frame_count(beats[-1], fps),
        "score_sha256": actual_sha,
        "score_rematched": score_rematched,
        "warnings": warnings,
        "utterances": utterances,
        "results": results,
        "events": events_json,
        "bindings": resolved_bindings,
        "transitions": transitions,
    }


def state_at_frame(state: dict[str, Any], frame_fps: int) -> dict[str, Any]:
    """Return the resolved state at a given output frame."""
    transitions = state["transitions"]
    frames = [t["frame_fps"] for t in transitions]
    idx = bisect.bisect_right(frames, frame_fps) - 1
    if idx < 0:
        idx = 0
    return transitions[idx]


def load_file(path: Path) -> dict[str, Any]:
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"script_events.json が見つかりません: {p}")
    size = p.stat().st_size
    if size > MAX_FILE_BYTES:
        _fail(f"ファイルサイズが上限（{MAX_FILE_BYTES} バイト）を超えています: {size}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        _fail(f"JSON の構文エラーです: {exc}")
    if not isinstance(data, dict):
        _fail("トップレベルは JSON オブジェクトである必要があります")
    return data


def export_state(state: dict[str, Any], out_dir: Path) -> tuple[Path, Path]:
    """Write deterministic events_timeline.tsv and state.json."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    tsv_path = out / "events_timeline.tsv"
    fieldnames = [
        "event_id",
        "utterance_id",
        "anchor",
        "source",
        "seconds",
        "frame_30",
        "frame_fps",
        "binding_id",
        "rank",
        "entity",
    ]
    with tsv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter="	", lineterminator="\n")
        writer.writeheader()
        for ev in state["events"]:
            writer.writerow(
                {
                    "event_id": ev["id"],
                    "utterance_id": ev["utterance"],
                    "anchor": ev["anchor"],
                    "source": ev["source"],
                    "seconds": f"{ev['seconds']:.6f}",
                    "frame_30": ev["frame_30"],
                    "frame_fps": ev["frame_fps"],
                    "binding_id": ev.get("binding", ""),
                    "rank": ev.get("rank", ""),
                    "entity": ev.get("entity", ""),
                }
            )

    json_path = out / "state.json"
    json_path.write_text(
        json.dumps(state, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return tsv_path, json_path


def run_cli(
    script_events_path: Path,
    score_path: Path,
    fps: Fraction,
    out_dir: Path,
) -> dict[str, Any]:
    data = load_file(script_events_path)
    state = evaluate(data, score_path, fps=fps)
    export_state(state, out_dir)
    return state


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate and export Phase 5 P0 script events state table.")
    parser.add_argument("--script-events", type=Path, required=True)
    parser.add_argument("--score", type=Path, required=True)
    parser.add_argument("--fps", type=rate, default=Fraction(30))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    state = run_cli(args.script_events, args.score, args.fps, args.out)
    print(
        f"Exported {len(state['events'])} events, {len(state['bindings'])} bindings, "
        f"{len(state['transitions'])} transitions to {args.out}"
    )
    for w in state["warnings"]:
        print("WARNING:", w)


if __name__ == "__main__":
    try:
        main()
    except (ScriptEventsError, ValueError, FileNotFoundError) as error:
        raise SystemExit(str(error)) from None
