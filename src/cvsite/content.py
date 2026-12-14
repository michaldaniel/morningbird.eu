"""Load the CV content: cv.yaml, optionally merged with cv.private.yaml.

The content folder lives outside this repository (default ~/Personal/CV, or $CV_CONTENT).
"""
import datetime as dt
import os
from pathlib import Path

import yaml

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def content_dir(override: str | None = None) -> Path:
    path = Path(override or os.environ.get("CV_CONTENT", "~/Personal/CV")).expanduser()
    if not (path / "cv.yaml").is_file():
        raise SystemExit(f"No cv.yaml in {path}. Pass --content or set CV_CONTENT.")
    return path


def merge(base, extra):
    """Mappings merge key by key; anything else in `extra` replaces the base value."""
    if isinstance(base, dict) and isinstance(extra, dict):
        out = dict(base)
        for key, value in extra.items():
            out[key] = merge(base[key], value) if key in base else value
        return out
    return extra


def fill(node, values):
    """Replace {placeholders} such as {years} in every string of the tree. Other braces stay as written."""
    if isinstance(node, str):
        for key, value in values.items():
            node = node.replace("{" + key + "}", str(value))
        return node
    if isinstance(node, list):
        return [fill(item, values) for item in node]
    if isinstance(node, dict):
        return {key: fill(value, values) for key, value in node.items()}
    return node


def years_since(start, today: dt.date) -> int:
    parts = str(start).split("-")
    year, month = int(parts[0]), int(parts[1]) if len(parts) > 1 else 1
    return (today.year - year) - (today.month < month)


def load(folder: Path, private: bool = False, today: dt.date | None = None) -> dict:
    cv = yaml.safe_load((folder / "cv.yaml").read_text(encoding="utf-8"))
    if private:
        cv = merge(cv, yaml.safe_load((folder / "cv.private.yaml").read_text(encoding="utf-8")))
    today = today or dt.date.today()
    starts = [str(job["startDate"]) for job in cv.get("work", []) if job.get("startDate")]
    return fill(cv, {"years": years_since(min(starts), today) if starts else 0})


def margin_notes(folder: Path) -> list[dict]:
    """The website's margin notes (copy/notes.yaml): phrase, title, note. None if the file is absent."""
    path = folder / "copy" / "notes.yaml"
    if not path.is_file():
        return []
    notes = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    for n in notes:
        missing = {"phrase", "title", "note"} - n.keys()
        if missing:
            raise SystemExit(f"{path}: a note is missing {', '.join(sorted(missing))}")
    return notes


def private_values(folder: Path) -> list[str]:
    """Every string in cv.private.yaml: none of them may ever appear in the public site."""
    path = folder / "cv.private.yaml"
    if not path.is_file():
        return []
    found: list[str] = []

    def walk(node):
        if isinstance(node, dict):
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
        elif node is not None:
            text = str(node).strip()
            if len(text) >= 6:
                found.append(text)
                if " " in text and len(text) < 40:  # phone numbers written without spaces
                    found.append(text.replace(" ", ""))

    walk(yaml.safe_load(path.read_text(encoding="utf-8")))
    return found


def month(value) -> str:
    """'2026-07' -> 'Jul 2026'; empty -> 'present'."""
    if not value:
        return "present"
    parts = str(value).split("-")
    return f"{MONTHS[int(parts[1]) - 1]} {parts[0]}" if len(parts) > 1 else parts[0]
