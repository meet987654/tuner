"""Read and write lists of Pydantic models as JSON Lines (one object per line, UTF-8)."""

from collections.abc import Iterable
from pathlib import Path
from typing import TypeVar

from pydantic import BaseModel, ValidationError

M = TypeVar("M", bound=BaseModel)


def write_jsonl(path: Path, items: Iterable[M]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for item in items:
            f.write(item.model_dump_json() + "\n")


def read_jsonl(path: Path, model: type[M]) -> list[M]:
    items: list[M] = []
    with path.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            if not line.strip():
                continue
            try:
                items.append(model.model_validate_json(line))
            except ValidationError as e:
                raise ValueError(f"{path}:{line_no}: invalid {model.__name__}: {e}") from e
    return items
