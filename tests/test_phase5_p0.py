"""Tests for Phase 5 P0 script_events (acceptance A1-A6 and validation)."""

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

import script_events as se
from score import load as load_score

ROOT = Path(__file__).resolve().parent.parent


def _write_hilbert_like_score(path: Path, prepend_rows: list[str] | None = None) -> str:
    """Create a valid 36-row score.tsv with utterances 30-33 matching design §6.1."""
    rows: list[tuple[int, int, str, str, str, str]] = []
    # Build rows 1..29 ending at frame 1632 (29 rows, each >= 24 frames)
    cur = 0
    if prepend_rows:
        for idx, text in enumerate(prepend_rows):
            end = cur + 30
            rows.append((cur, end, text, text, f"先頭{idx+1}", f"先頭{idx+1}"))
            cur = end
    # Fill 29 rows so utterance 30 starts at 1632 (when prepend_rows is None)
    base_len = 56
    for i in range(1, 30):
        end = 1632 if (i == 29 and not prepend_rows) else cur + base_len
        t = f"ダミー発話{i}番目です。"
        rows.append((cur, end, t, t, f"見出し{i}", f"強調{i}"))
        cur = end

    # Utterances 30-33 with exact durations 89, 77, 84, 60 (1632..1942 when no prepend)
    u30_33 = [
        (89, "まず１台目の１番。次は１台目の２番と、２台目の１番。", "まずいちだいめのいちばん。次はいちだいめのにばんと、にだいめのいちばん。", "最初の３人は", "この順番"),
        (77, "その次は３人、次は４人。斜めの列をひとつずつ。", "その次はさんにん、次はよにん。斜めの列をひとつずつ。", "３人、４人…", "斜めに進む"),
        (84, "どの列も必ず終わるから、どんなに遠い席にも番が来ます。", "どの列も必ず終わるから、どんなに遠い席にも番が来ます。", "どんな席にも", "順番が来る"),
        (60, "あとはこの順に、空いた奇数の部屋へご案内。", "あとはこの順に、あいた奇数の部屋へご案内。", "この順番で", "奇数の部屋へ"),
    ]
    for dur, text, reading, lead, hit in u30_33:
        rows.append((cur, cur + dur, text, reading, lead, hit))
        cur += dur

    # Rows 34..36
    for i in range(34, 37):
        t = f"ダミー発話{i}番目です。"
        rows.append((cur, cur + 50, t, t, f"見出し{i}", f"強調{i}"))
        cur += 50

    lines = ["start\tend\ttext\treading\tlead\thit"]
    for s, e, text, reading, lead, hit in rows:
        lines.append(f"{s}\t{e}\t{text}\t{reading}\t{lead}\t{hit}")
    content = "\n".join(lines) + "\n"
    path.write_text(content, encoding="utf-8")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sample_spec(score_sha256: str) -> dict:
    return {
        "version": 1,
        "score_sha256": score_sha256,
        "utterances": [
            {"id": "u-0030", "row": 30, "text": "まず１台目の１番。次は１台目の２番と、２台目の１番。", "alias": "発話30"},
            {"id": "u-0031", "row": 31, "text": "その次は３人、次は４人。斜めの列をひとつずつ。", "alias": "発話31"},
            {"id": "u-0032", "row": 32, "text": "どの列も必ず終わるから、どんなに遠い席にも番が来ます。", "alias": "発話32"},
            {"id": "u-0033", "row": 33, "text": "あとはこの順に、空いた奇数の部屋へご案内。", "alias": "発話33"},
        ],
        "entities": [
            {"id": "room-1", "kind": "room", "label": "１号室", "attrs": {"room": 1}},
            {"id": "room-3", "kind": "room", "label": "３号室", "attrs": {"room": 3}},
            {"id": "room-5", "kind": "room", "label": "５号室", "attrs": {"room": 5}},
        ],
        "palettes": [
            {
                "id": "by-diagonal",
                "by": "result",
                "value": "diagonal",
                "colors": {
                    "2": "#4A90E2",
                    "3": "#E25C4A",
                    "4": "#50C878",
                    "5": "#F5A623",
                    "6": "#9B59B6",
                },
            }
        ],
        "tables": [
            {
                "id": "seating",
                "op": "table",
                "grid": {
                    "rows": {"attr": "bus", "from": 1, "to": 5},
                    "cols": {"attr": "seat", "from": 1, "to": 5},
                    "id_template": "guest-b{bus}s{seat}",
                },
                "derive": [{"name": "diagonal", "calc": "sum", "attrs": ["bus", "seat"]}],
            }
        ],
        "groups": [
            {
                "id": "bus-order",
                "op": "order",
                "source": "seating",
                "sort": [{"by": "diagonal"}, {"by": "bus"}],
                "output": "boardingOrder",
            },
            {
                "id": "room-allocation",
                "op": "map",
                "input": "boardingOrder",
                "rule": "odd_rooms",
                "output": "roomAllocation",
            },
        ],
        "bindings": [
            {
                "id": "b-marker",
                "use": "marker",
                "from": "boardingOrder",
                "palette": "by-diagonal",
                "reveal": [
                    {
                        "utterance": "u-0030",
                        "steps": [1, 3],
                        "anchors": [
                            {"anchor": "まず", "fraction": "0"},
                            {"anchor": "次は", "fraction": "1/3"},
                            {"anchor": "２台目の１番", "fraction": "2/3"},
                        ],
                    },
                    {"utterance": "u-0031", "steps": [4, 10], "every": "1/7"},
                    {"utterance": "u-0032", "steps": [11, 15], "every": "1/5"},
                ],
            },
            {
                "id": "b-label",
                "use": "label",
                "from": "boardingOrder",
                "palette": "by-diagonal",
                "template": "{bus}台目・{seat}番　→　{rank}人目",
            },
            {
                "id": "b-rooms",
                "use": "destination",
                "from": "roomAllocation",
                "phase": "show",
                "ranks": [1, 3],
                "utterance": "u-0033",
                "when": {"fraction": 0},
            },
            {
                "id": "b-move",
                "use": "destination",
                "from": "roomAllocation",
                "phase": "move",
                "ranks": [1, 3],
                "utterance": "u-0033",
                "when": [
                    {"rank": 1, "fraction": "0"},
                    {"rank": 2, "fraction": "0.14"},
                    {"rank": 3, "fraction": "0.28"},
                ],
            },
            {
                "id": "b-rank",
                "use": "label",
                "from": "boardingOrder",
                "palette": "by-diagonal",
                "template": "{rank}",
                "utterance": "u-0033",
            },
            {
                "id": "b-lamp",
                "use": "lamp",
                "from": "roomAllocation",
                "utterance": "u-0033",
                "when": [
                    {"rank": 1, "fraction": "0.42"},
                    {"rank": 2, "fraction": "0.542"},
                    {"rank": 3, "fraction": "0.664"},
                ],
            },
            {
                "id": "b-formula",
                "use": "formula",
                "from": "roomAllocation",
                "ranks": [1, 3],
                "template": "{rank}人目　２ × {rank} − １ ＝ {room}",
                "utterance": "u-0033",
                "when": {"fraction": 0},
            },
        ],
    }


class AcceptanceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.score_path = self.tmp / "score.tsv"
        self.sha = _write_hilbert_like_score(self.score_path)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_a1_a2_shift_override_30fps_and_60fps(self) -> None:
        base_spec = _sample_spec(self.sha)
        shifted_spec = copy.deepcopy(base_spec)
        shifted_spec["bindings"][0]["reveal"][0]["anchors"][1]["override"] = {"shift": 0.3}

        base_30 = se.evaluate(base_spec, self.score_path, fps=Fraction(30))
        shift_30 = se.evaluate(shifted_spec, self.score_path, fps=Fraction(30))
        base_60 = se.evaluate(base_spec, self.score_path, fps=Fraction(60))
        shift_60 = se.evaluate(shifted_spec, self.score_path, fps=Fraction(60))

        def marker_frames(state: dict) -> dict[int, int]:
            b = next(x for x in state["bindings"] if x["id"] == "b-marker")
            return {it["rank"]: it["frame_fps"] for it in b["items"] if it["rank"] in (1, 2, 3)}

        b30, s30 = marker_frames(base_30), marker_frames(shift_30)
        b60, s60 = marker_frames(base_60), marker_frames(shift_60)

        # A1: 2nd person delayed by 9 frames at 30fps (1662 -> 1671) and 18 at 60fps (3324 -> 3342)
        self.assertEqual((b30[2], s30[2]), (1662, 1671))
        self.assertEqual(s30[2] - b30[2], 9)
        self.assertEqual((b60[2], s60[2]), (3324, 3342))
        self.assertEqual(s60[2] - b60[2], 18)

        # A2: 1st and 3rd persons unchanged
        self.assertEqual(b30[1], s30[1])
        self.assertEqual(b30[3], s30[3])
        self.assertEqual(b60[1], s60[1])
        self.assertEqual(b60[3], s60[3])

    def test_a3_a4_diagonal_order_odd_rooms_and_shared_bindings(self) -> None:
        state = se.evaluate(_sample_spec(self.sha), self.score_path, fps=Fraction(30))

        # A3: diagonal order matches §6.2 (first 15)
        expected_15 = [
            (1, 1), (1, 2), (2, 1), (1, 3), (2, 2),
            (3, 1), (1, 4), (2, 3), (3, 2), (4, 1),
            (1, 5), (2, 4), (3, 3), (4, 2), (5, 1),
        ]
        order = state["results"]["boardingOrder"]
        actual_15 = [(r["bus"], r["seat"]) for r in order[:15]]
        self.assertEqual(actual_15, expected_15)

        alloc = state["results"]["roomAllocation"]
        r3 = next(r for r in alloc if r["entity"] == "guest-b2s1")
        self.assertEqual(r3["rank"], 3)
        self.assertEqual(r3["room"], 5)

        # A4: formula, label, destination, lamp all reference room 5 and consistent color
        by_id = {b["id"]: b for b in state["bindings"]}
        formula_r3 = next(i for i in by_id["b-formula"]["items"] if i["rank"] == 3)
        self.assertEqual(formula_r3["text"], "3人目　２ × 3 − １ ＝ 5")
        self.assertEqual(formula_r3["values"]["room"], 5)

        move_r3 = next(i for i in by_id["b-move"]["items"] if i["rank"] == 3)
        lamp_r3 = next(i for i in by_id["b-lamp"]["items"] if i["rank"] == 3)
        self.assertEqual(move_r3["values"]["room"], 5)
        self.assertEqual(lamp_r3["values"]["room"], 5)
        self.assertGreater(lamp_r3["frame_fps"], move_r3["frame_fps"])

        marker_r3 = next(i for i in by_id["b-marker"]["items"] if i["rank"] == 3)
        rank_r3 = next(i for i in by_id["b-rank"]["items"] if i["rank"] == 3)
        self.assertEqual(marker_r3["color"], "#E25C4A")
        self.assertEqual(rank_r3["color"], marker_r3["color"])

    def test_a5_rematch_after_prepend_row(self) -> None:
        spec = _sample_spec(self.sha)
        # Insert 1 new row at the start of score.tsv (SHA-256 changes)
        new_score = self.tmp / "score_inserted.tsv"
        _write_hilbert_like_score(new_score, prepend_rows=["新しく先頭に追加した発話です。"])

        state = se.evaluate(spec, new_score, fps=Fraction(30))
        self.assertTrue(state["score_rematched"])
        self.assertEqual(state["utterances"]["u-0030"]["row"], 31)
        self.assertEqual(state["utterances"]["u-0033"]["row"], 34)

        r3 = next(r for r in state["results"]["roomAllocation"] if r["entity"] == "guest-b2s1")
        self.assertEqual((r3["rank"], r3["room"]), (3, 5))

    def test_a6_ambiguous_rematch_stops_with_candidates(self) -> None:
        spec = _sample_spec(self.sha)
        dup_score = self.tmp / "score_dup.tsv"
        # Duplicate utterance 30's text at row 1
        _write_hilbert_like_score(
            dup_score,
            prepend_rows=["まず１台目の１番。次は１台目の２番と、２台目の１番。"],
        )
        with self.assertRaises(se.ScriptEventsError) as ctx:
            se.evaluate(spec, dup_score, fps=Fraction(30))
        msg = str(ctx.exception)
        self.assertIn("u-0030", msg)
        self.assertIn("1", msg)
        self.assertIn("31", msg)


class ValidationAndFeatureTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.score_path = self.tmp / "score.tsv"
        self.sha = _write_hilbert_like_score(self.score_path)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_rejects_unknown_ops_transforms_and_keys(self) -> None:
        # Unknown op in group
        spec = _sample_spec(self.sha)
        spec["groups"].append({"id": "bad", "op": "exec", "output": "x"})
        with self.assertRaises(se.ScriptEventsError) as ctx:
            se.evaluate(spec, self.score_path)
        self.assertIn("未知の操作", str(ctx.exception))

        # Unknown op in event includes utterance ID
        spec = _sample_spec(self.sha)
        spec["events"] = [{"id": "ev-bad", "utterance": "u-0030", "op": "run", "fraction": 0}]
        with self.assertRaises(se.ScriptEventsError) as ctx:
            se.evaluate(spec, self.score_path)
        self.assertIn("u-0030", str(ctx.exception))
        self.assertIn("ev-bad", str(ctx.exception))
        self.assertIn("未知の操作", str(ctx.exception))

        # Unknown map transform
        spec = _sample_spec(self.sha)
        spec["groups"][1]["rule"] = "eval_expr"
        with self.assertRaises(se.ScriptEventsError):
            se.evaluate(spec, self.score_path)

        # Disallowed key (e.g. command / url)
        spec = _sample_spec(self.sha)
        spec["url"] = "https://example.invalid"
        with self.assertRaises(se.ScriptEventsError):
            se.evaluate(spec, self.score_path)

        # Boolean as number
        spec = _sample_spec(self.sha)
        spec["bindings"][0]["reveal"][0]["anchors"][0]["fraction"] = True
        with self.assertRaises(se.ScriptEventsError):
            se.evaluate(spec, self.score_path)

    def test_anchor_validation_and_reading_field(self) -> None:
        # Half-width digit does not match full-width digit
        spec = _sample_spec(self.sha)
        spec["bindings"][0]["reveal"][0]["anchors"][2]["anchor"] = "2台目の1番"
        with self.assertRaises(se.ScriptEventsError) as ctx:
            se.evaluate(spec, self.score_path)
        self.assertIn("u-0030", str(ctx.exception))

        # Ambiguous anchor without occurrence ("１番" appears twice in u-0030)
        spec = _sample_spec(self.sha)
        spec["bindings"][0]["reveal"][0]["anchors"][0]["anchor"] = "１番"
        with self.assertRaises(se.ScriptEventsError) as ctx:
            se.evaluate(spec, self.score_path)
        self.assertIn("occurrence", str(ctx.exception))

        # With occurrence=2 it succeeds
        spec["bindings"][0]["reveal"][0]["anchors"][0]["occurrence"] = 2
        se.evaluate(spec, self.score_path)

        # field: "reading" works with kana
        spec = _sample_spec(self.sha)
        spec["bindings"][0]["reveal"][0]["anchors"][2] = {
            "anchor": "にだいめのいちばん",
            "field": "reading",
            "fraction": "2/3",
        }
        se.evaluate(spec, self.score_path)

    def test_mutually_exclusive_fields(self) -> None:
        # override seconds + shift
        spec = _sample_spec(self.sha)
        spec["bindings"][0]["reveal"][0]["anchors"][1]["override"] = {"seconds": 55.5, "shift": 0.3}
        with self.assertRaises(se.ScriptEventsError):
            se.evaluate(spec, self.score_path)

        # order sort + events
        spec = _sample_spec(self.sha)
        spec["events"] = [{"id": "ev1", "utterance": "u-0030", "fraction": 0, "entity": "guest-b1s1"}]
        spec["groups"][0]["events"] = ["ev1"]
        with self.assertRaises(se.ScriptEventsError):
            se.evaluate(spec, self.score_path)

    def test_order_by_events_check_sort_and_when_after(self) -> None:
        spec = _sample_spec(self.sha)
        spec["events"] = [
            {"id": "ev-1", "utterance": "u-0030", "fraction": "0", "entity": "guest-b1s1"},
            {"id": "ev-2", "utterance": "u-0030", "fraction": "1/3", "entity": "guest-b2s1"},
            {"id": "ev-3", "utterance": "u-0030", "fraction": "2/3", "entity": "guest-b1s2"},
            {"id": "ev-arrive", "utterance": "u-0033", "fraction": "0.37"},
        ]
        # Intentionally swap rank 2 & 3 vs diagonal sort -> check_sort emits warning
        spec["groups"][0] = {
            "id": "bus-order",
            "op": "order",
            "source": "seating",
            "events": ["ev-1", "ev-2", "ev-3"],
            "check_sort": [{"by": "sum:bus+seat"}, {"by": "bus"}],
            "output": "boardingOrder",
        }
        # Simplify bindings for 3-item result, test preview/move + after+shift lamp
        spec["bindings"] = [
            {
                "id": "b-preview",
                "use": "destination",
                "from": "roomAllocation",
                "phase": "preview",
                "utterance": "u-0033",
                "when": {"fraction": 0},
            },
            {
                "id": "b-move",
                "use": "destination",
                "from": "roomAllocation",
                "phase": "move",
                "when": {"event": "ev-arrive"},
            },
            {
                "id": "b-lamp",
                "use": "lamp",
                "from": "roomAllocation",
                "when": {"after": "ev-arrive", "shift": 0.1},
            },
        ]
        state = se.evaluate(spec, self.score_path, fps=Fraction(30))
        self.assertTrue(any("一致しません" in w for w in state["warnings"]))
        by_id = {b["id"]: b for b in state["bindings"]}
        self.assertEqual(
            by_id["b-lamp"]["items"][0]["frame_30"] - by_id["b-move"]["items"][0]["frame_30"],
            3,  # 0.1s * 30fps = 3 frames
        )

    def test_sum_sort_and_map_identity_shift(self) -> None:
        spec = _sample_spec(self.sha)
        spec["groups"][0]["sort"] = [{"by": "sum:bus+seat"}, {"by": "bus"}]
        spec["groups"].append(
            {"id": "g-id", "op": "map", "input": "boardingOrder", "rule": "identity", "output": "idMap"}
        )
        spec["groups"].append(
            {"id": "g-sh", "op": "map", "input": "boardingOrder", "rule": "shift", "k": 10, "output": "shiftMap"}
        )
        state = se.evaluate(spec, self.score_path)
        self.assertEqual(state["results"]["idMap"][2]["room"], 3)
        self.assertEqual(state["results"]["shiftMap"][2]["room"], 13)

    def test_template_rejects_expressions(self) -> None:
        spec = _sample_spec(self.sha)
        spec["bindings"][-1]["template"] = "{rank + 1}号室"
        with self.assertRaises(se.ScriptEventsError):
            se.evaluate(spec, self.score_path)

    def test_determinism_and_export(self) -> None:
        spec = _sample_spec(self.sha)
        out1 = self.tmp / "out1"
        out2 = self.tmp / "out2"
        s1 = se.evaluate(spec, self.score_path, fps=Fraction(30))
        s2 = se.evaluate(spec, self.score_path, fps=Fraction(30))
        t1, j1 = se.export_state(s1, out1)
        t2, j2 = se.export_state(s2, out2)
        self.assertEqual(t1.read_bytes(), t2.read_bytes())
        self.assertEqual(j1.read_bytes(), j2.read_bytes())
        # state_at_frame lookup works
        st_before = se.state_at_frame(s1, 1661)
        st_at = se.state_at_frame(s1, 1662)
        self.assertEqual(len(st_before["bindings"]["b-marker"]), 1)
        self.assertEqual(len(st_at["bindings"]["b-marker"]), 2)

    def test_produce_cli_without_and_with_script_events(self) -> None:
        # Without --script-events: existing template preview still works cleanly
        tpl = ROOT / "templates" / "explainer_short"
        res = subprocess.run(
            [
                sys.executable,
                str(ROOT / "produce.py"),
                "preview",
                "--cells",
                str(tpl / "layout.json"),
                "--score",
                str(tpl / "score.tsv"),
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, res.stderr)

        # With --script-events and --state-dir: exports state table
        se_path = self.tmp / "script_events.json"
        # Minimal valid script_events for explainer_short score.tsv
        _, rows = load_score(tpl / "score.tsv")
        mini = {
            "version": 1,
            "score_sha256": se.file_sha256(tpl / "score.tsv"),
            "utterances": [{"id": "u-0001", "row": 1, "text": rows[0]["text"]}],
            "entities": [{"id": "e1", "kind": "guest", "label": "A", "attrs": {"n": 1}}],
            "tables": [{"id": "t1", "op": "table", "rows": ["e1"]}],
            "groups": [{"id": "g1", "op": "order", "source": "t1", "sort": [{"by": "n"}], "output": "ord"}],
            "bindings": [{"id": "b1", "use": "label", "from": "ord", "utterance": "u-0001", "when": {"fraction": 0}}],
        }
        se_path.write_text(json.dumps(mini, ensure_ascii=False), encoding="utf-8")
        state_dir = self.tmp / "state_out"
        res2 = subprocess.run(
            [
                sys.executable,
                str(ROOT / "produce.py"),
                "preview",
                "--cells",
                str(tpl / "layout.json"),
                "--score",
                str(tpl / "score.tsv"),
                "--script-events",
                str(se_path),
                "--state-dir",
                str(state_dir),
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(res2.returncode, 0, res2.stderr)
        self.assertTrue((state_dir / "events_timeline.tsv").is_file())
        self.assertTrue((state_dir / "state.json").is_file())



    def test_cycle_out_of_range_and_word_timing_priority(self) -> None:
        # Circular reference in map groups
        spec = _sample_spec(self.sha)
        spec["groups"] = [
            {"id": "g1", "op": "map", "input": "resB", "rule": "identity", "output": "resA"},
            {"id": "g2", "op": "map", "input": "resA", "rule": "identity", "output": "resB"},
        ]
        spec["bindings"] = []
        with self.assertRaises(se.ScriptEventsError) as ctx:
            se.evaluate(spec, self.score_path)
        self.assertIn("循環参照", str(ctx.exception))

        # out_of_range: error (default) vs clamp
        spec = _sample_spec(self.sha)
        spec["events"] = [{"id": "ev-oor", "utterance": "u-0030", "fraction": "0.9", "offset": 5.0}]
        with self.assertRaises(se.ScriptEventsError):
            se.evaluate(spec, self.score_path)
        spec["out_of_range"] = "clamp"
        clamped = se.evaluate(spec, self.score_path)
        self.assertTrue(any("発話範囲外" in w for w in clamped["warnings"]))

        # anchor without fraction -> fallback to start with warning
        spec = _sample_spec(self.sha)
        spec["events"] = [{"id": "ev-nofrac", "utterance": "u-0030", "anchor": "次は"}]
        st_warn = se.evaluate(spec, self.score_path)
        ev_nf = next(e for e in st_warn["events"] if e["id"] == "ev-nofrac")
        self.assertEqual(ev_nf["source"], "start")
        self.assertEqual(ev_nf["frame_30"], 1632)
        self.assertTrue(any("仮配置" in w for w in st_warn["warnings"]))

        # word_timings beats fraction, override beats word_timings
        spec = _sample_spec(self.sha)
        spec["events"] = [{"id": "ev-wt", "utterance": "u-0030", "anchor": "次は", "fraction": "1/3"}]
        st_word = se.evaluate(
            spec,
            self.score_path,
            word_timings={("u-0030", "次は", 1): Fraction(1650)},
        )
        ev_wt = next(e for e in st_word["events"] if e["id"] == "ev-wt")
        self.assertEqual(ev_wt["source"], "word")
        self.assertEqual(ev_wt["frame_30"], 1650)

        spec["events"][0]["override"] = {"seconds": 55.5}
        st_ov = se.evaluate(
            spec,
            self.score_path,
            word_timings={("u-0030", "次は", 1): Fraction(1650)},
        )
        ev_ov = next(e for e in st_ov["events"] if e["id"] == "ev-wt")
        self.assertEqual(ev_ov["source"], "override")
        self.assertEqual(ev_ov["frame_30"], 1665)

if __name__ == "__main__":
    unittest.main()
