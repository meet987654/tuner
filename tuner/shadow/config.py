"""Shadow proxy configuration, read from YAML. See configs/shadow.yaml."""

from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field

from tuner.bench.config import SystemConfig
from tuner.shadow.store import DEFAULT_DB


class ShadowConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    primary: SystemConfig
    candidate: SystemConfig
    db: Path = DEFAULT_DB
    workers: int = Field(default=1, ge=1)
    max_pending: int = Field(default=100, ge=1)


def load_shadow_config(path: Path) -> ShadowConfig:
    return ShadowConfig.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
