"""Generate site/design/tokens.css from design/tokens.json (Sonnenstand).

tokens.json is the single source. Every colour, spacing, radius and gradient
token becomes a custom property on :root, a "{name}" value becomes
var(--name), the two families become --font-sans and --font-mono, and every
type style becomes one class. Run: python3 design/build_tokens.py
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "design" / "tokens.json"
TARGET = ROOT / "site" / "design" / "tokens.css"

HEADER = ("/* Sonnenstand — generated from design/tokens.json by design/build_tokens.py. "
          "Do not edit. */")
ALIAS = re.compile(r"^\{([a-z0-9-]+)\}$")


def token_families(tokens):
    """(family, token list) for colour and every other {"tokens": [...]} family."""
    yield "color", tokens["color"]["tokens"]
    for family, body in tokens.items():
        if family not in ("color", "type") and isinstance(body, dict) and "tokens" in body:
            yield family, body["tokens"]


def build_css(tokens):
    entries = [t for _, family in token_families(tokens) for t in family]
    names = {t["name"] for t in entries}
    lines = [HEADER, "", ":root {"]
    for t in entries:
        alias = ALIAS.match(t["value"])
        if alias and alias.group(1) not in names:
            raise ValueError(f"{t['name']} aliases unknown token {alias.group(1)}")
        value = f"var(--{alias.group(1)})" if alias else t["value"]
        lines.append(f"  --{t['name']}: {value};")
    for family, stack in tokens["type"]["families"].items():
        lines.append(f"  --font-{family}: {stack};")
    lines.append("}")
    for group in tokens["type"]["groups"]:
        for style in group["styles"]:
            family = style.get("family", group["family"])
            lines += [
                "",
                f".{style['name']} {{",
                f"  font-family: var(--font-{family});",
                f"  font-size: {style['fontSize']};",
                f"  line-height: {style['lineHeight']};",
                f"  font-weight: {style['fontWeight']};",
                f"  letter-spacing: {style.get('letterSpacing', 'normal')};",
                "}",
            ]
    return "\n".join(lines) + "\n"


def main():
    tokens = json.loads(SOURCE.read_text(encoding="utf-8"))
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(build_css(tokens), encoding="utf-8")
    print(f"Wrote {TARGET.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
