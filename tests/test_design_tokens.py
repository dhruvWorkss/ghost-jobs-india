"""The design system is enforced, not just documented: these tests read web/css/tokens.css and the rest of the
frontend source and fail if contrast drops below WCAG AA, a removed colour comes back, or a raw colour leaks
into a component."""
import re
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web"
TOKENS = (WEB / "css" / "tokens.css").read_text(encoding="utf-8")


def token(name):
    m = re.search(rf"--{re.escape(name)}:\s*(#[0-9a-fA-F]{{6}})\b", TOKENS)
    assert m, f"--{name} is not a hex token"
    return m.group(1)


def luminance(hex_):
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a, b):
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


SURFACES = ("bg", "surface", "elevated")
TEXT = ("text", "muted", "faint")
DATA = ("teal", "blue", "violet", "amber", "rose")


def test_text_levels_pass_aa_on_every_surface():
    for t in TEXT:
        for s in SURFACES:
            assert contrast(token(t), token(s)) >= 4.5, f"--{t} on --{s}: {contrast(token(t), token(s)):.2f}"


def test_data_and_label_colours_pass_aa_on_every_surface():
    for c in DATA:
        for s in SURFACES:
            assert contrast(token(c), token(s)) >= 4.5, f"--{c} on --{s}"


def test_text_on_a_teal_fill_passes_aa():
    assert contrast(token("on-teal"), token("teal")) >= 4.5
    assert contrast(token("on-teal"), token("teal-hover")) >= 4.5


def test_focus_ring_has_non_text_contrast_against_all_surfaces():
    for s in SURFACES:
        assert contrast(token("teal"), token(s)) >= 3.0


def test_the_three_surface_levels_are_distinguishable_in_order():
    lums = [luminance(token(s)) for s in SURFACES]
    assert lums == sorted(lums) and len(set(lums)) == 3


def test_label_tokens_map_to_the_agreed_hues():
    for label, hue in (("c-new", "teal"), ("c-recent", "blue"), ("c-old", "amber"), ("c-warn", "rose")):
        assert re.search(rf"--{label}:\s*var\(--{hue}\)", TOKENS), label
    assert re.search(r"--series-1:\s*var\(--blue\)", TOKENS) and re.search(r"--series-2:\s*var\(--violet\)", TOKENS)


def test_removed_colours_and_page_accents_stay_removed():
    for gone in ("--gold", "--sky", "--slate", "--peach", "--a-rgb", "data-page"):
        assert gone not in TOKENS, gone
    source = "\n".join(p.read_text(encoding="utf-8") for p in list((WEB / "css").glob("*.css")) + list((WEB / "js").rglob("*.js")))
    for gone in ("--gold", "--sky", "--slate", "--peach", "a-rgb", "dataset.page", "nav-teal", "tint("):
        assert gone not in source, gone


def test_components_use_tokens_not_raw_colours():
    """Raw hex or rgb colours are allowed only in tokens.css, apart from black and white used inside shadows."""
    pattern = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\((?!\s*(?:var\(|\$\{|0\s*,\s*0\s*,\s*0|255\s*,\s*255\s*,\s*255))", re.I)
    for p in list((WEB / "css").glob("*.css")) + list((WEB / "js").rglob("*.js")):
        if p.name == "tokens.css":
            continue
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            if "data:image/svg" in line:          # the select arrow is an inline image
                continue
            assert not pattern.search(line), f"{p.name}:{n} has a raw colour: {line.strip()[:90]}"


def test_each_label_has_its_own_shape_in_the_chip_styles():
    css = (WEB / "css" / "components.css").read_text(encoding="utf-8")
    shapes = {"new": "border-radius: 50%", "recent": "border-radius: 2px", "old": "polygon(50% 0, 100% 100%, 0 100%)", "may_not_be_hiring": "polygon(50% 0, 100% 50%, 50% 100%, 0 50%)"}
    for label, shape in shapes.items():
        assert re.search(rf"\.chip\.{label}::before\s*\{{[^}}]*{re.escape(shape)}", css), label


def test_inter_is_self_hosted_with_system_fallbacks_and_a_licence():
    assert (WEB / "fonts" / "inter-latin-wght-normal.woff2").stat().st_size > 20_000
    assert (WEB / "fonts" / "LICENSE-Inter.txt").exists()
    assert re.search(r"--font:\s*\"Inter\",\s*system-ui", TOKENS)
    assert "fonts.googleapis" not in (WEB / "index.html").read_text(encoding="utf-8")
