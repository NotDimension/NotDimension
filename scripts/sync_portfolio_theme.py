"""Synchronise profile graphics with the public portfolio CSS.

Only annotated colour attributes are updated after initial migration.
Every graphic colour follows the portfolio palette; geometry, portraits and data are retained.
"""
import argparse
import colorsys
import hashlib
import html
import json
from pathlib import Path
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "https://raw.githubusercontent.com/NotDimension/NotDimension.github.io/main/src/index.css"
RAW_PREFIX = "https://raw.githubusercontent.com/NotDimension/NotDimension/main/assets/"
REQUIRED = ("background", "foreground", "card", "muted-foreground", "primary", "accent", "accent-foreground", "border")
TAG = re.compile(r'<[A-Za-z][^<>]*>')
COLOR_ATTR = re.compile(r'(?<![\w:-])(fill|stroke|stop-color)="(#[0-9a-fA-F]{6})"')
MARKER = re.compile(r'\bdata-theme-(fill|stroke|stop-color)="([a-z0-9-]+)"')

def rgb(value):
    return tuple(int(value[i:i+2], 16) for i in (1, 3, 5))

def hex_color(channels):
    return "#" + "".join(f"{max(0, min(255, round(c))):02X}" for c in channels)

def mix(a, b, fraction):
    return hex_color(x * (1 - fraction) + y * fraction for x, y in zip(rgb(a), rgb(b)))

def parse_color(value):
    """Accept hexadecimal colours, HSL channels/wrappers and RGB wrappers."""
    value = value.strip()
    if re.fullmatch(r"#[0-9a-fA-F]{3}", value):
        return "#" + "".join(c * 2 for c in value[1:].upper()), 1
    if re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        return value.upper(), 1
    mode = "hsl"
    if value.startswith(("hsl(", "rgb(", "hsla(", "rgba(")) and value.endswith(")"):
        mode = value[:3]
        value = value[value.index("(")+1:-1]
    parts = value.replace(",", " ").replace("/", " / ").split()
    alpha = 1
    if "/" in parts:
        i = parts.index("/")
        raw = parts[i+1]
        alpha = float(raw.rstrip("%")) / (100 if raw.endswith("%") else 1)
        parts = parts[:i]
    elif len(parts) == 4:
        raw = parts.pop()
        alpha = float(raw.rstrip("%")) / (100 if raw.endswith("%") else 1)
    if len(parts) != 3 or not 0 <= alpha <= 1:
        raise ValueError("Unsupported colour declaration")
    if mode == "rgb":
        channels = [float(x.rstrip("%")) * (2.55 if x.endswith("%") else 1) for x in parts]
        if not all(0 <= x <= 255 for x in channels):
            raise ValueError("Invalid RGB channels")
        return hex_color(channels), alpha
    if not parts[1].endswith("%") or not parts[2].endswith("%"):
        raise ValueError("Expected HSL saturation and lightness percentages")
    h, s, l = float(parts[0].removesuffix("deg")) % 360 / 360, float(parts[1][:-1])/100, float(parts[2][:-1])/100
    if not (0 <= s <= 1 and 0 <= l <= 1):
        raise ValueError("Invalid HSL channels")
    return hex_color(x * 255 for x in colorsys.hls_to_rgb(h, l, s)), alpha

def resolve_token(tokens, key, chain=()):
    if key in chain or key not in tokens:
        raise ValueError(f"Missing or cyclic CSS token: {key}")
    value = tokens[key].strip()
    alias = re.fullmatch(r'var\(--([\w-]+)\)', value)
    if alias:
        return resolve_token(tokens, alias[1], chain + (key,))
    return parse_color(value)

def parse_theme(css):
    css = re.sub(r'/\*[\s\S]*?\*/', '', css)
    blocks = {}
    for selector, mode in ((r'(?<![\w-]):root', "light"), (r'(?<![\w.-])\.dark', "dark")):
        candidates = re.findall(selector + r'\s*\{([^{}]*)\}', css)
        if not candidates:
            raise ValueError(f"Missing {mode} CSS theme")
        tokens = {}
        for block in candidates:
            tokens.update(re.findall(r'--([\w-]+)\s*:\s*([^;{}]+);', block))
        blocks[mode] = tokens
    # The site also overrides light tokens in an unlayered :root:not(.dark) rule.
    # These declarations take precedence over the base layer.
    light_overrides = {}
    for block in re.findall(r':root:not\(\s*\.dark\s*\)\s*\{([^{}]*)\}', css):
        light_overrides.update(re.findall(r'--([\w-]+)\s*:\s*([^;{}]+);', block))
    result = {}
    for mode in ("light", "dark"):
        tokens = {**blocks["light"], **(light_overrides if mode == "light" else blocks["dark"])}
        raw = {key: resolve_token(tokens, key) for key in REQUIRED}
        bg = raw["background"][0]
        colors = {key: mix(bg, col, alpha) for key, (col, alpha) in raw.items()}
        brand = colors["primary"] if mode == "light" else colors["accent"]
        result[mode] = {
            "bg": bg, "panel": colors["card"], "fg": colors["foreground"],
            "muted": colors["muted-foreground"], "border": colors["border"],
            "brand": brand, "accent": colors["accent"],
            "on-accent": colors["accent-foreground"],
            "end": mix(bg, "#000000" if mode == "dark" else "#FFFFFF", .28),
            "shine": mix(brand, "#FFFFFF" if mode == "dark" else "#000000", .34),
            "brand-soft": mix(brand, colors["foreground"], .28),
            "brand-mid": mix(brand, colors["foreground"], .14),
            "heat0": mix(bg, colors["muted-foreground"], .12),
            **{f"heat{i}": mix(bg, brand, f) for i, f in enumerate((.35, .55, .75, 1), 1)},
        }
    return result

# Migrate the existing artwork once, with semantic roles rather than repeatedly
# substituting whichever hex colours happen to be present in the current file.
DARK = {
    "#252525":"bg", "#242424":"bg", "#202020":"bg", "#171717":"end",
    "#292826":"end", "#292929":"panel", "#303030":"panel",
    "#2D2C2A":"panel", "#2E2D2B":"panel", "#2E2E2E":"panel", "#333333":"panel",
    "#EAE4E7":"fg", "#B1ADB0":"muted", "#BDB8B9":"muted", "#C2BDBF":"muted",
    "#57534D":"border", "#ECB935":"brand", "#FFE180":"shine",
    "#393735":"heat0", "#69512A":"heat1", "#9A7028":"heat2",
    "#CC982C":"heat3", "#F2C64C":"heat4",
}
LIGHT = {
    "#EAE4E7":"bg", "#F4EFF2":"bg", "#F7F3F5":"bg", "#F8F5F6":"end",
    "#FAF7F8":"panel", "#FFFCFD":"panel", "#2E2E2E":"panel",
    "#252525":"fg", "#615C60":"muted", "#605A5F":"muted", "#625B61":"muted",
    "#C9BFC3":"border", "#A56812":"brand", "#9C5E0D":"brand", "#ECB935":"accent",
    "#E9E1E4":"heat0", "#E6C895":"heat1", "#CB994D":"heat2",
    "#A96D1B":"heat3", "#7D4C10":"heat4",
}

# Previously fixed client colours and diagram highlights now follow the brand.
# Use semantic mappings for legacy surface/text colours; classify other legacy
# colours once. Never modify image data or text content.
LEGACY_NEUTRALS = {
    "#1B1B1B": "end", "#F3EFF1": "bg", "#FCFAFB": "panel",
    "#C5BFC1": "muted", "#2D2B29": "panel",
    "#C0B9BE": "border", "#666369": "muted",
}
SECONDARY_HIGHLIGHTS = {
    "#9DC6DA": "brand-mid", "#A9C991": "brand-soft", "#C39AF4": "brand",
    "#386982": "brand-mid", "#47753E": "brand-soft", "#7953A6": "brand",
    "#48713B": "brand-soft", "#376C85": "brand-mid", "#74539B": "brand",
}

def legacy_role(color, mode, project=False):
    if color in LEGACY_NEUTRALS:
        return LEGACY_NEUTRALS[color]
    if project:
        return "brand"
    if color in SECONDARY_HIGHLIGHTS:
        return SECONDARY_HIGHLIGHTS[color]
    h, lightness, saturation = colorsys.rgb_to_hls(*(v / 255 for v in rgb(color)))
    if saturation >= .18:
        return "brand"
    if mode == "dark":
        return "panel" if lightness < .30 else "muted" if lightness < .78 else "fg"
    return "fg" if lightness < .30 else "muted" if lightness < .65 else "panel"

def recolor_svg(svg, palette, mode, project=False):
    mapping = DARK if mode == "dark" else LIGHT
    def tag_update(match):
        tag = match[0]
        marked = dict(MARKER.findall(tag))
        additions = []
        def update_color(m):
            attr, old = m.groups()
            role = marked.get(attr)
            if role is None:
                role = mapping.get(old.upper()) or legacy_role(old.upper(), mode, project)
                additions.append(f' data-theme-{attr}="{role}"')
            return f'{attr}="{palette[role]}"'
        tag = COLOR_ATTR.sub(update_color, tag)
        if additions:
            end = "/>" if tag.endswith("/>") else ">"
            tag = tag[:-len(end)] + "".join(additions) + end
        return tag
    result = TAG.sub(tag_update, svg)
    if ET.fromstring(result).tag != "{http://www.w3.org/2000/svg}svg":
        raise ValueError("Invalid SVG namespace")
    return result

def render_readme(readme, themes):
    """Update only theme-controlled image URLs, not prose or hyperlink targets."""
    dark = themes["dark"]
    revision = hashlib.sha256(("full-theme-v2:" + json.dumps(themes, sort_keys=True)).encode()).hexdigest()[:12]
    def update_tag(match):
        tag = match[0]
        mode = "light" if 'prefers-color-scheme: light' in tag else "dark"
        p = themes[mode]
        def update_url(m):
            attr, raw = m.groups()
            url = html.unescape(raw)
            if url.startswith("./assets/") and urlsplit(url).path.endswith(".svg"):
                url = RAW_PREFIX + url[len("./assets/"):]
            u = urlsplit(url)
            q = dict(parse_qsl(u.query, keep_blank_values=True))
            if u.netloc == "img.shields.io" and u.path.startswith("/badge/") and q.get("style") == "for-the-badge":
                label = u.path.split("/badge/", 1)[1]
                primary = label.startswith(("PORTFOLIO-", "PROFILE_TOOLKIT-"))
                color = dark["accent"] if primary else dark["panel"]
                path = re.sub(r'-[0-9A-Fa-f]{6}$', "-" + color[1:], u.path)
                if path == u.path and not re.search(r'-[0-9A-Fa-f]{6}$', u.path):
                    return m[0]
                q["logoColor"] = (dark["on-accent"] if primary else dark["brand"])[1:]
                q["color"] = color[1:]
                u = u._replace(path=path)
            elif u.netloc == "streak-stats.demolab.com" and q.get("user") == "NotDimension":
                for key, role in {
                    "background":"bg", "border":"border", "stroke":"border", "ring":"brand", "fire":"brand",
                    "currStreakNum":"fg", "sideNums":"fg", "currStreakLabel":"brand", "sideLabels":"fg", "dates":"muted",
                }.items():
                    q[key] = p[role][1:]
            elif url.startswith(RAW_PREFIX) and u.path.endswith(".svg"):
                q["v"] = revision
            else:
                return m[0]
            return f'{attr}="{html.escape(urlunsplit(u._replace(query=urlencode(q))), quote=True)}"'
        return re.sub(r'\b(src|srcset)="([^"]+)"', update_url, tag)
    return re.sub(r'<(?:img|source)\b[^<>]*>', update_tag, readme)

def pin_asset_urls(readme, revision):
    """Point each local SVG at an immutable commit containing its exact bytes."""
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Expected a full Git commit SHA")
    prefix = RAW_PREFIX.removesuffix("main/assets/")
    def update_tag(match):
        def update_url(m):
            attr, raw = m.groups()
            url = html.unescape(raw)
            parsed = urlsplit(url)
            if url.startswith("./assets/") and parsed.path.endswith(".svg"):
                relative = parsed.path[len("./assets/"):]
            elif url.startswith(prefix):
                path = parsed.path.removeprefix(urlsplit(prefix).path)
                ref, sep, relative = path.partition("/assets/")
                if not sep or not re.fullmatch(r"main|[0-9a-f]{40}", ref) or not relative.endswith(".svg"):
                    return m[0]
            else:
                return m[0]
            return f'{attr}="{html.escape(prefix + revision + "/assets/" + relative, quote=True)}"'
        return re.sub(r'\b(src|srcset)="([^"]+)"', update_url, match[0])
    return re.sub(r'<(?:img|source)\b[^<>]*>', update_tag, readme)

def managed_assets(root):
    assets = root / "assets"
    for pattern in ("banner-*.svg", "dashboard-*.svg", "architecture-*.svg", "project-*.svg",
                    "work-*.svg", "clients-*.svg", "activity-*.svg", "craft-*.svg",
                    "features-*.svg", "handbook-*.svg", "icons/*.svg", "avatars/*.svg"):
        yield from sorted(assets.glob(pattern))

def sync(root, css):
    themes = parse_theme(css)
    updates = {}
    for path in sorted(set(managed_assets(root))):
        mode = "light" if path.stem.endswith("-light") else "dark"
        updates[path] = recolor_svg(path.read_text(encoding="utf-8"), themes[mode], mode, project=path.name.startswith("project-"))
    readme = root / "README.md"
    updates[readme] = render_readme(readme.read_text(encoding="utf-8"), themes)
    updates[root / "assets" / "portfolio-theme.json"] = json.dumps({"source": SOURCE, "themes": themes}, indent=2, sort_keys=True) + "\n"
    # Prepare and validate all updates before changing anything.
    changed = 0
    for path, content in updates.items():
        if not path.exists() or path.read_text(encoding="utf-8") != content:
            path.write_text(content, encoding="utf-8")
            changed += 1
    return changed, themes

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--css", type=Path, help="Read a local CSS file instead of the portfolio source")
    parser.add_argument("--pin-assets", metavar="COMMIT", help="Pin README SVG URLs to a commit after saving the generated assets")
    args = parser.parse_args()
    if args.pin_assets:
        readme = ROOT / "README.md"
        original = readme.read_text(encoding="utf-8")
        updated = pin_asset_urls(original, args.pin_assets)
        if updated != original:
            readme.write_text(updated, encoding="utf-8")
        return
    if args.css:
        css = args.css.read_text(encoding="utf-8")
    else:
        req = Request(SOURCE, headers={"User-Agent": "NotDimension-profile-theme"})
        with urlopen(req, timeout=20) as response:
            data = response.read(2_000_001)
        if len(data) > 2_000_000:
            raise ValueError("Portfolio CSS exceeds size limit")
        css = data.decode("utf-8")
    changed, themes = sync(ROOT, css)
    print(f"Synced {changed} files. Dark accent: {themes['dark']['brand']}; light accent: {themes['light']['brand']}")

if __name__ == "__main__":
    main()
