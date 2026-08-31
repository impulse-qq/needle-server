from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_tools(path: str) -> list[dict[str, Any]]:
    """Load and validate the raw JSON schemas consumed by Needle."""
    tool_path = Path(path)
    try:
        data = json.loads(tool_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"tool catalog not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"tool catalog is not valid JSON: {path}") from exc

    return validate_tools(data)


def validate_tools(data: Any) -> list[dict[str, Any]]:
    """Validate raw tool schemas from a file or an HTTP request."""
    if not isinstance(data, list) or not data:
        raise ValueError("tool catalog must contain at least one tool")

    for index, tool in enumerate(data):
        if not isinstance(tool, dict):
            raise ValueError(f"tool at index {index} must be an object")
        if not isinstance(tool.get("name"), str) or not tool["name"].strip():
            raise ValueError(f"tool at index {index} must have a name")
        if not isinstance(tool.get("parameters"), dict):
            raise ValueError(f"tool {tool.get('name', index)} must have parameters")
        if not isinstance(tool["parameters"].get("properties", {}), dict):
            raise ValueError(f"tool {tool['name']} parameters.properties must be an object")

    return data
