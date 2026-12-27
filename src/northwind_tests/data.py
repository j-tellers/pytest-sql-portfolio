import json
from pathlib import Path
from typing import Any

import pytest


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load_json_cases(path: Path, id_field: str) -> list[object]:
    return [
        pytest.param(case, id=case[id_field])
        for case in load_json(path)
    ]
