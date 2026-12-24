"""Long-term memory: facts about each user, saved to memory.json and reloaded in later sessions."""
import json
from pathlib import Path

FILE = Path(__file__).parent / "memory.json"


def _read():
    return json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}


def load(user):
    return _read().get(user, [])


def save(user, fact):
    data = _read()
    facts = data.setdefault(user, [])
    if fact not in facts:
        facts.append(fact)
    FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return facts
