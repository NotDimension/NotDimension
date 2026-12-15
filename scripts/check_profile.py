"""Validate repository-hosted README images and SVG documents without network access."""
import argparse
import base64
import binascii
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET

SVG = "{http://www.w3.org/2000/svg}svg"
RAW = "raw.githubusercontent.com"

class Images(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []
    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if value and ((tag == "img" and key == "src") or (tag == "source" and key == "srcset")):
                self.urls.extend(part.strip().split()[0] for part in value.split(",") if part.strip())
    handle_startendtag = handle_starttag

def image_urls(markdown):
    parser = Images()
    parser.feed(markdown)
    return parser.urls + re.findall(r'!\[[^\]]*\]\(<?([^\s)>]+)>?(?:\s+"[^"]*")?\)', markdown)

def asset_path(url, root, repository, branch):
    parsed = urlsplit(url)
    if parsed.scheme or parsed.netloc:
        prefix = f"/{repository}/"
        if parsed.hostname != RAW or not parsed.path.startswith(prefix):
            return None
        ref, sep, relative = parsed.path[len(prefix):].partition("/")
        if not sep or not (ref == branch or re.fullmatch(r"[0-9a-f]{40}", ref)):
            return None
        path = unquote(relative)
    else:
        path = unquote(parsed.path)
    candidate = (root / path).resolve()
    if not candidate.is_relative_to(root.resolve()):
        raise ValueError(f"Image path escapes repository: {url}")
    return candidate

def validate_svg(path):
    doc = ET.parse(path).getroot()
    if doc.tag != SVG:
        raise ValueError("Invalid SVG root namespace")
    for node in doc.iter():
        for key, value in node.attrib.items():
            if key.split("}")[-1] == "href" and value.startswith("data:image/"):
                _, separator, data = value.partition(";base64,")
                if not separator or not data:
                    raise ValueError("Invalid embedded image")
                try:
                    if not base64.b64decode(data, validate=True):
                        raise ValueError("Empty embedded image")
                except binascii.Error as exc:
                    raise ValueError("Invalid embedded image base64") from exc

def validate(root, repository, branch="main"):
    errors = []
    readme = root / "README.md"
    if not readme.is_file():
        return ["README.md is missing"]
    for url in sorted(set(image_urls(readme.read_text(encoding="utf-8")))):
        try:
            path = asset_path(url, root, repository, branch)
            if path is None:
                continue
            if not path.is_file():
                raise ValueError("Referenced image is missing")
            if path.suffix.lower() == ".svg":
                validate_svg(path)
        except (ValueError, OSError, ET.ParseError) as exc:
            errors.append(f"{url}: {exc}")
    return errors

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--repository", default="NotDimension/NotDimension")
    parser.add_argument("--branch", default="main")
    args = parser.parse_args()
    errors = validate(args.root, args.repository, args.branch)
    if errors:
        print("\n".join(errors))
        raise SystemExit(1)
    print("README local image references and SVG documents are valid.")

if __name__ == "__main__":
    main()
