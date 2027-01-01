"""Load .env.local / .env from the project root (written by `neon deploy`), if present.

Variables already set in the environment always win.
"""
import os
from pathlib import Path

for _name in (".env.local", ".env"):
    _file = Path(__file__).resolve().parents[2] / _name
    if _file.is_file():
        for _line in _file.read_text().splitlines():
            _key, _sep, _value = _line.strip().partition("=")
            if _sep and not _key.startswith("#"):
                os.environ.setdefault(_key.removeprefix("export ").strip(),
                                      _value.strip().strip("\"'"))
