"""Sonnenstand drift checks: tokens.css is what the generator makes from
tokens.json, and the stylesheets speak only in tokens (no hex colours, no
font faces, no custom property that nothing defines)."""

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "design"))

from build_tokens import build_css  # noqa: E402

TOKENS = json.loads((ROOT / "design" / "tokens.json").read_text(encoding="utf-8"))
TOKENS_CSS = ROOT / "site" / "design" / "tokens.css"
STYLESHEETS = [
    ROOT / "site" / "design" / "components.css",
    ROOT / "site" / "monitor" / "monitor.css",
    ROOT / "site" / "style.css",
]
SCRIPTS = [
    ROOT / "site" / "app.js",
    ROOT / "site" / "monitor" / "monitor.js",
]

COMMENT = re.compile(r"/\*.*?\*/", re.S)
DECLARED = re.compile(r"(--[\w-]+)\s*:")
USED = re.compile(r"var\(\s*(--[\w-]+)")
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
FONT = re.compile(r"(?<![\w-])font(?:-family)?\s*:\s*([^;}]+)")
ALLOWED_FONTS = {"var(--font-sans)", "var(--font-mono)", "inherit"}


def css(path):
    return COMMENT.sub("", path.read_text(encoding="utf-8"))


def test_tokens_css_is_the_generator_output():
    assert TOKENS_CSS.read_text(encoding="utf-8") == build_css(TOKENS), (
        "site/design/tokens.css drifted: run python3 design/build_tokens.py")


def test_every_token_and_type_style_reaches_css():
    defined = set(DECLARED.findall(css(TOKENS_CSS)))
    families = [TOKENS["color"]] + [
        body for name, body in TOKENS.items()
        if name not in ("color", "type") and isinstance(body, dict) and "tokens" in body
    ]
    for family in families:
        for token in family["tokens"]:
            assert f"--{token['name']}" in defined, token["name"]
    assert {"--font-sans", "--font-mono"} <= defined
    for group in TOKENS["type"]["groups"]:
        for style in group["styles"]:
            assert f".{style['name']} {{" in css(TOKENS_CSS), style["name"]
    assert "--focus: var(--canopy-5);" in css(TOKENS_CSS)


def test_unknown_alias_fails_loudly():
    broken = {"color": {"tokens": [{"name": "focus", "value": "{nope}"}]},
              "type": {"families": {}, "groups": []}}
    with pytest.raises(ValueError, match="nope"):
        build_css(broken)


@pytest.mark.parametrize("sheet", STYLESHEETS, ids=lambda p: p.name)
def test_stylesheet_uses_only_defined_custom_properties(sheet):
    # Tokens come from tokens.css; component parameters (--value, --sun, ...)
    # are declared with a default in a stylesheet.
    defined = set(DECLARED.findall(css(TOKENS_CSS)))
    for other in STYLESHEETS:
        defined |= set(DECLARED.findall(css(other)))
    undefined = set(USED.findall(css(sheet))) - defined
    assert not undefined, f"{sheet.name} uses undefined {sorted(undefined)}"


@pytest.mark.parametrize("sheet", STYLESHEETS, ids=lambda p: p.name)
def test_stylesheet_has_no_raw_colours_or_faces(sheet):
    text = css(sheet)
    assert not HEX.findall(text), f"{sheet.name} has hex colours {HEX.findall(text)}"
    faces = {value.strip() for value in FONT.findall(text)} - ALLOWED_FONTS
    assert not faces, f"{sheet.name} names font faces {faces}"


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: p.name)
def test_script_has_no_raw_colours(script):
    # Scripts read colours from the tokens at runtime, never spell them out.
    found = HEX.findall(script.read_text(encoding="utf-8"))
    assert not found, f"{script.name} has hex colours {found}"
