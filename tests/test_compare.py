import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tuner.cli import app
from tuner.report.compare import compare_runs, load_run, render_markdown

runner = CliRunner()


def write_run(
    folder: Path,
    systems: dict[str, list[tuple[str, int, int]]],
    failed: frozenset[str] = frozenset(),
) -> Path:
    """A minimal run folder: utterances.jsonl rows of (id, wer_norm errors, wer_norm length)."""
    folder.mkdir(parents=True)
    with (folder / "utterances.jsonl").open("w", encoding="utf-8") as f:
        for name, clips in systems.items():
            for uid, errors, length in clips:
                row = {
                    "system": name,
                    "id": uid,
                    "wer_norm_errors": errors,
                    "wer_norm_len": length,
                    "failed": uid in failed,
                }
                f.write(json.dumps(row) + "\n")
    return folder


def clips(n: int, errors: int = 2, length: int = 10) -> list[tuple[str, int, int]]:
    return [(f"u{i:03d}", errors, length) for i in range(n)]


def test_identical_runs_give_zero_change_with_ci_containing_zero(tmp_path: Path) -> None:
    rows = [(f"u{i:03d}", i % 5, 10) for i in range(60)]
    a = write_run(tmp_path / "a", {"m": rows})
    b = write_run(tmp_path / "b", {"m": rows})
    s = compare_runs(a, b)["systems"][0]
    assert s["change"]["diff"] == 0
    assert s["change"]["low"] <= 0 <= s["change"]["high"]
    assert s["b_worse_share"] == 0  # ties are never counted as worse


def test_mismatched_clip_ids_raise(tmp_path: Path) -> None:
    a = write_run(tmp_path / "a", {"m": clips(10)})
    b = write_run(tmp_path / "b", {"m": clips(9) + [("other", 2, 10)]})
    with pytest.raises(ValueError, match="clip sets differ.*u009.*other"):
        compare_runs(a, b)


def test_mismatched_reference_lengths_raise(tmp_path: Path) -> None:
    a = write_run(tmp_path / "a", {"m": clips(10)})
    b = write_run(tmp_path / "b", {"m": clips(9) + [("u009", 2, 11)]})
    with pytest.raises(ValueError, match="reference lengths differ"):
        compare_runs(a, b)


def test_known_shift_is_detected(tmp_path: Path) -> None:
    # A: 2 errors per 10 words everywhere. B: one extra error on every clip, so +10 points.
    rows_a = [(f"u{i:03d}", 2 + i % 3, 10) for i in range(100)]
    rows_b = [(uid, e + 1, n) for uid, e, n in rows_a]
    a = write_run(tmp_path / "a", {"m": rows_a})
    b = write_run(tmp_path / "b", {"m": rows_b})
    s = compare_runs(a, b)["systems"][0]
    assert s["change"]["diff"] == pytest.approx(0.10)
    assert s["change"]["low"] > 0
    assert s["b_worse_share"] == 1.0


def test_direction_is_b_minus_a(tmp_path: Path) -> None:
    a = write_run(tmp_path / "a", {"m": [(f"u{i}", 3, 10) for i in range(30)]})
    b = write_run(tmp_path / "b", {"m": [(f"u{i}", 1, 10) for i in range(30)]})
    s = compare_runs(a, b)["systems"][0]
    assert s["change"]["diff"] == pytest.approx(-0.20)
    assert s["change"]["high"] < 0
    assert s["b_worse_share"] == 0


def test_same_seed_is_reproducible(tmp_path: Path) -> None:
    a = write_run(tmp_path / "a", {"m": [(f"u{i}", i % 4, 8) for i in range(40)]})
    b = write_run(tmp_path / "b", {"m": [(f"u{i}", (i + 1) % 4, 8) for i in range(40)]})
    assert compare_runs(a, b) == compare_runs(a, b)


def test_systems_in_one_run_only_are_listed_not_hidden(tmp_path: Path) -> None:
    a = write_run(tmp_path / "a", {"m": clips(5), "tiny": clips(5)})
    b = write_run(tmp_path / "b", {"m": clips(5), "new": clips(5)})
    result = compare_runs(a, b)
    assert [s["system"] for s in result["systems"]] == ["m"]
    assert result["only_in_a"] == ["tiny"]
    assert result["only_in_b"] == ["new"]
    md = render_markdown(result)
    assert "only in run A: tiny" in md
    assert "only in run B: new" in md


def test_named_system_missing_from_a_run_raises(tmp_path: Path) -> None:
    a = write_run(tmp_path / "a", {"m": clips(5), "tiny": clips(5)})
    b = write_run(tmp_path / "b", {"m": clips(5)})
    with pytest.raises(ValueError, match=r"tiny \(not in B\)"):
        compare_runs(a, b, ["tiny"])


def test_failed_clips_are_kept_and_reported(tmp_path: Path) -> None:
    a = write_run(tmp_path / "a", {"m": clips(5)})
    b = write_run(tmp_path / "b", {"m": clips(5, errors=10)}, failed=frozenset({"u001"}))
    result = compare_runs(a, b)
    assert result["systems"][0]["clips"] == 5
    assert result["systems"][0]["failed_b"] == 1
    assert "1 in B" in render_markdown(result)


def test_duplicate_ids_raise(tmp_path: Path) -> None:
    a = write_run(tmp_path / "a", {"m": clips(3) + [("u000", 1, 10)]})
    with pytest.raises(ValueError, match="twice"):
        load_run(a)


def test_cli_writes_json_and_markdown(tmp_path: Path) -> None:
    a = write_run(tmp_path / "clean", {"m": clips(20)})
    b = write_run(tmp_path / "tel", {"m": clips(20, errors=3)})
    result = runner.invoke(app, ["compare", str(a), str(b), "--system", "m"])
    assert result.exit_code == 0, result.output
    out = b / "compare_vs_clean.json"
    data = json.loads(out.read_text("utf-8"))
    assert data["systems"][0]["change"]["diff"] == pytest.approx(0.10)
    assert "| m | 20 | 20.0 | 30.0 | +10.0 |" in out.with_suffix(".md").read_text("utf-8")
    assert "+10.0" in result.output


def test_cli_reports_mismatch_as_error(tmp_path: Path) -> None:
    a = write_run(tmp_path / "a", {"m": clips(5)})
    b = write_run(tmp_path / "b", {"m": clips(4)})
    result = runner.invoke(app, ["compare", str(a), str(b)])
    assert result.exit_code == 1
    assert "clip sets differ" in result.output
