"""Print the settings that your .env overrides, with secret values masked.

Run from backend/:
    PYTHONPATH=. ./venv/Scripts/python.exe scripts/env_diff.py
"""
from app.core.config import Settings

SECRET_NAME_HINTS = ("KEY", "TOKEN", "PASSWORD", "SECRET")


def is_secret(name: str) -> bool:
    return any(hint in name.upper() for hint in SECRET_NAME_HINTS)


def main() -> None:
    live = Settings()
    default = Settings(_env_file=None)
    changed = [name for name in live.model_fields if getattr(live, name) != getattr(default, name)]
    print(f"{len(changed)} settings differ from code defaults:\n")
    for name in sorted(changed):
        value = getattr(live, name)
        shown = "(empty)" if value in ("", None) else "***set***" if is_secret(name) else value
        print(f"{name} = {shown}")


if __name__ == "__main__":
    main()
