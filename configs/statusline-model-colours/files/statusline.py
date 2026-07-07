#!/usr/bin/env python3
"""Claude Code status line: model name coloured by cost tier + context usage gauge.

Cost tier colours (cheapest -> most expensive), 256-colour ANSI:
  Haiku  pale blue (153), Sonnet teal (80), Opus violet (141),
  Fable/Mythos soft red (203); anything unrecognised grey (245).
Context gauge: green < 60%, orange 60-90%, red > 90%.
"""
import json
import sys

GREY = 245

MODEL_COLOURS = [
    ("haiku", 153),
    ("sonnet", 80),
    ("opus", 141),
    ("fable", 203),
    ("mythos", 203),
]


def colour(text, code):
    return f"\033[38;5;{code}m{text}\033[0m"


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        print("Claude")
        return

    model = data.get("model") or {}
    model_id = (model.get("id") or "").lower()
    name = model.get("display_name") or model_id or "Claude"

    code = next((c for key, c in MODEL_COLOURS if key in model_id), GREY)
    parts = [colour(name, code)]

    used = (data.get("context_window") or {}).get("used_percentage")
    if used is not None:
        pct = round(used)
        ctx_code = 40 if pct < 60 else (214 if pct <= 90 else 196)
        parts.append(colour(f"Context: {pct}%", ctx_code))

    print(f" {colour('·', GREY)} ".join(parts))


if __name__ == "__main__":
    main()
