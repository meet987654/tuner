"""The tables of a hinglish-numbers report. tuner/report/render.py lays them out."""

from typing import Any

MODE_LABELS = {"strict": "STRICT", "sound_alike": "SOUND-ALIKE"}
INTRO = (
    "Main score: amounts, phone numbers, PIN codes and IDs heard exactly. Higher is better. "
    "STRICT accepts correct spellings only; SOUND-ALIKE also accepts the common misspellings "
    "listed in docs/scoring.md. Systems are ranked by the STRICT main score. Intervals are "
    "95% Wilson intervals. No WER or CER: the references are Roman and most outputs are not."
)
APART = "Dates and names are reported here and are not part of the main score."


def _cell(score: dict[str, Any] | None) -> str:
    if not score:
        return "n/a"
    return (
        f"{score['hits']}/{score['total']} = {100 * score['estimate']:.1f} "
        f"({100 * score['low']:.1f}–{100 * score['high']:.1f})"
    )


def tables(scores: dict[str, Any]) -> list[tuple[str, str, list[str], list[list[str]]]]:
    """(title, note, header, rows) for every table."""
    systems = scores["systems"]
    main, apart = [], []
    for system in systems:
        for mode, label in MODE_LABELS.items():
            row = system[mode]
            main.append(
                [system["name"], label, _cell(row["main"])]
                + [_cell(row["by_type"][t]) for t in ("amount", "phone", "pin", "id")]
            )
            apart.append([system["name"], label, _cell(row["dates"]), _cell(row["names"])])
    pairs = []
    for p in scores["pairs"]:
        d = p["diff"]
        better = p["a"] if d["estimate"] > 0 else p["b"]
        clear = d["low"] > 0 or d["high"] < 0
        pairs.append(
            [
                f"{p['a']} − {p['b']}",
                f"{100 * d['estimate']:.1f} ({100 * d['low']:.1f} to {100 * d['high']:.1f})",
                f"{better} better" if clear else "no clear difference",
            ]
        )
    out = [
        (
            "Main score",
            INTRO,
            ["System", "Mode", "Main % (95% CI)", "Amounts", "Phones", "PINs", "IDs"],
            main,
        ),
        ("Dates and names", APART, ["System", "Mode", "Dates", "Names"], apart),
    ]
    if pairs:
        out.append(
            (
                "Pairwise differences",
                "STRICT main score, paired bootstrap over utterances.",
                ["Pair", "Difference, points (95% CI)", "Verdict"],
                pairs,
            )
        )
    return out
