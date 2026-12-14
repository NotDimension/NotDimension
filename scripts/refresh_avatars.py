"""Cache valid public Discord avatars, keeping the previous image on failure."""
from pathlib import Path
from urllib.request import Request, urlopen
import base64
import re
import time

ROOT = Path(__file__).resolve().parents[1]
IDS = ["424010707034570779","1293164546005012512","1223739092366524497","1229446325133901949","849599398043844619","964672784829648946","1421622802376691712","1048602893302898688","1046036934297927690","913847712691126363"]
README = ROOT / "README.md"
PROJECTS = {"424010707034570779":"kritshr","1293164546005012512":"caliber","1223739092366524497":"al","1229446325133901949":"bobbster","849599398043844619":"delay","964672784829648946":"caleb","1421622802376691712":"ollie","1048602893302898688":"oofer","1046036934297927690":"swyftt","913847712691126363":"gems"}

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
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="128" height="128" viewBox="0 0 128 128"><defs><clipPath id="c"><circle cx="64" cy="64" r="57"/></clipPath></defs><circle cx="64" cy="64" r="61" fill="#252525" stroke="#ECB935" stroke-width="2"/><image x="7" y="7" width="114" height="114" clip-path="url(#c)" preserveAspectRatio="xMidYMid slice" xlink:href="data:{mime};base64,{encoded}"/></svg>'
    (ROOT / "assets" / "avatars" / f"{user_id}.svg").write_text(svg, encoding="utf-8")

def update_project_header(user_id):
    """Embed cached image data in the project header so GitHub renders one aligned image."""
    project = PROJECTS[user_id]
    avatar = (ROOT / "assets" / "avatars" / f"{user_id}.svg").read_text(encoding="utf-8")
    match = re.search(r'(?:xlink:)?href="(data:image/(?:png|jpeg|gif|webp);base64,[A-Za-z0-9+/=]+)"', avatar)
    if not match:
        return
    path = ROOT / "assets" / f"project-{project}.svg"
    svg = path.read_text(encoding="utf-8")
    image = f'<image x="17" y="17" width="66" height="66" preserveAspectRatio="xMidYMid slice" clip-path="url(#portrait)" xlink:href="{match[1]}"/>'
    result, count = re.subn(r'<g id="portrait-content">.*?</g>', lambda _: '<g id="portrait-content">' + image + '</g>', svg, flags=re.S)
    if count != 1:
        raise ValueError(f"Expected one portrait slot for {project}")
    if result != svg:
        path.write_text(result, encoding="utf-8")

def main():
    content = README.read_text(encoding="utf-8")
    for user_id in IDS:
        url = f"https://japi.rest/discord/v1/user/{user_id}/avatar?size=128"
        try:
            refresh(user_id, url)
            print(f"Updated {user_id}")
        except (OSError, ValueError) as exc:
            print(f"Kept cached avatar or placeholder for {user_id}: {exc}")
        update_project_header(user_id)
        content = content.replace(url, f"./assets/avatars/{user_id}.svg")
        time.sleep(0.5)
    README.write_text(content, encoding="utf-8")

if __name__ == "__main__":
    main()
