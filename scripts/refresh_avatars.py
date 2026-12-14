"""Cache valid public Discord avatars, keeping the previous image on failure."""
from pathlib import Path
from urllib.request import Request, urlopen
import base64
import time

ROOT = Path(__file__).resolve().parents[1]
IDS = ["424010707034570779","1293164546005012512","1223739092366524497","1229446325133901949","849599398043844619","964672784829648946","1421622802376691712","1048602893302898688","1046036934297927690","913847712691126363"]
README = ROOT / "README.md"

def mime_of(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    return None

def refresh(user_id, url):
    request = Request(url, headers={"User-Agent": "NotDimension-avatar-cache", "Accept": "image/*"})
    with urlopen(request, timeout=12) as response:
        data = response.read(1_000_001)
    mime = mime_of(data)
    if not mime or len(data) > 1_000_000:
        raise ValueError("Invalid avatar response")
    encoded = base64.b64encode(data).decode("ascii")
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="128" height="128" viewBox="0 0 128 128"><defs><clipPath id="c"><rect width="128" height="128" rx="22"/></clipPath></defs><rect width="128" height="128" rx="22" fill="#252525"/><image width="128" height="128" clip-path="url(#c)" preserveAspectRatio="xMidYMid slice" xlink:href="data:{mime};base64,{encoded}"/></svg>'
    (ROOT / "assets" / "avatars" / f"{user_id}.svg").write_text(svg, encoding="utf-8")

def main():
    content = README.read_text(encoding="utf-8")
    for user_id in IDS:
        url = f"https://japi.rest/discord/v1/user/{user_id}/avatar?size=128"
        try:
            refresh(user_id, url)
            print(f"Updated {user_id}")
        except (OSError, ValueError) as exc:
            print(f"Kept cached avatar or placeholder for {user_id}: {exc}")
        content = content.replace(url, f"./assets/avatars/{user_id}.svg")
        time.sleep(0.5)
    README.write_text(content, encoding="utf-8")

if __name__ == "__main__":
    main()
