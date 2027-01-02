#!/usr/bin/env python3
"""Build the project pages on willtoforge.com from each project's public repo.

Each project in projects.json has a public showcase repo (for example
DougieWilDaBeast/skill-engine-public) holding README.md and images/. This script
turns that README into /<slug>/index.html in the site's own look, copies the
pictures to /<slug>/img/, makes the card picture, and rewrites the Projects
cards on the home page and the sitemap.

    pip install markdown pillow        # and ffmpeg, for the moving pictures
    python3 _projects/build.py               # clones each public repo
    python3 _projects/build.py --src DIR     # uses existing clones in DIR/<repo>

The showcase repos are written by a publish step from the private repos, so the
words are changed there, not here. Run this again after a showcase changes.
"""
import argparse
import datetime
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import markdown
from PIL import Image, ImageDraw, ImageFont

OWNER = "DougieWilDaBeast"
SITE = "https://willtoforge.com"
ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent

# Sections of a showcase README that are about the repo, not the project.
DROP_SECTIONS = {"what is in this repository"}


def load_readme(repo_dir: Path, owner: str = OWNER) -> tuple[str, str]:
    text = (repo_dir / "README.md").read_text(encoding="utf-8")
    m = re.match(r"\s*# (.+)\n", text)
    if not m:
        sys.exit(f"{repo_dir.name}: README has no '# Title' first line")
    title, body = m.group(1).strip(), text[m.end():]
    # Drop mermaid diagrams: GitHub draws them, a plain page can't.
    body = re.sub(r"```mermaid\n.*?```\n?", "", body, flags=re.S)
    # Drop repo-only sections, from their heading to the next ## heading.
    out, skip = [], False
    for line in body.splitlines(keepends=True):
        h = re.match(r"## (.+)", line)
        if h:
            skip = h.group(1).strip().lower() in DROP_SECTIONS
        if not skip:
            out.append(line)
    body = "".join(out)
    body = body.replace('src="images/', 'src="img/').replace("](images/", "](img/")
    # Links to other files in the showcase repo point at that file on GitHub.
    blob = f"https://github.com/{owner}/{repo_dir.name}/blob/HEAD/"
    body = re.sub(r"\]\((?!https?:|#|mailto:|img/)([^)\s]+)\)", lambda m: f"]({blob}{m.group(1)})", body)
    return title, body


def render(md_text: str) -> str:
    return markdown.markdown(
        md_text,
        extensions=["tables", "fenced_code", "toc", "md_in_html"],
        extension_configs={"toc": {"permalink": False}},
        output_format="html",
    )


def page(p: dict, body_html: str, shots: str = "") -> str:
    t, tag = html.escape(p["title"]), html.escape(p["tagline"])
    url = f"{SITE}/{p['slug']}/"
    owner = p.get("owner", OWNER)  # for a repo that lives in an organisation
    repo = f"https://github.com/{owner}/{p['repo']}"
    return TEMPLATE.format(
        title=t, tagline=tag, page_title=html.escape(p["page_title"]), url=url, repo=repo,
        repo_short=f"{owner}/{p['repo']}", status=html.escape(p["status"]), body=body_html,
        play=play_html(p), film=video_html(p), shots=shots, hook=f'\n<p class="hook">{html.escape(p["hook"])}</p>' if p.get("hook") else "", tag_line=f'\n<p class="lead">{tag}</p>' if shots else "", again=play_html(p) if shots else "", banner=banner_html(p), schema=schema_html(p, url), clips=CLIPS_JS if "<video class=\"clip\"" in body_html else "", crumb="Apps" if p.get("section") == "apps" else "Projects",
    )


def play_html(p: dict) -> str:
    link = p.get("link")
    if not link:
        return ""
    return (f'\n<p class="play"><a class="btn" href="{html.escape(link["url"])}">'
            f'{html.escape(link["label"])}</a></p>'
            + (f'\n<p class="playnote">{html.escape(link["note"])}</p>' if link.get("note") else ""))


def banner_html(p: dict) -> str:
    """Safari on an iPhone shows its own small App Store bar for this."""
    m = re.search(r"apps\.apple\.com/app/id(\d+)", p.get("link", {}).get("url", ""))
    return f'\n<meta name="apple-itunes-app" content="app-id={m.group(1)}">' if m else ""


def schema_html(p: dict, url: str) -> str:
    """An app's details in the form search engines read (schema.org)."""
    s = p.get("schema")
    if not s:
        return ""
    data = {"@context": "https://schema.org", "@type": "SoftwareApplication", "name": p["title"],
            "description": p["tagline"], "url": url, "image": f"{url}img/share.jpg", **s,
            "author": {"@type": "Person", "name": "Will Douglas", "url": f"{SITE}/about/"},
            "publisher": {"@type": "Organization", "name": "WillToForge", "url": f"{SITE}/"}}
    return f'\n<script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>'


def video_html(p: dict) -> str:
    """The project's film, served from /media/ (kept outside /<slug>/, which is rebuilt)."""
    v = p.get("video")
    if not v:
        return ""
    return (f'\n<video class="film" controls playsinline preload="none" poster="{html.escape(v["poster"])}" '
            f'width="1280" height="720" aria-label="{html.escape(v["label"])}">'
            f'<source src="{html.escape(v["src"])}" type="video/mp4"></video>')


def card_html(p: dict) -> str:
    if p.get("section") == "apps" and p.get("link"):  # an app: its store button is on the card
        return (
            f'<div class="app">\n'
            f'<img src="/{p["slug"]}/img/card.png" alt="" width="72" height="72">\n'
            f'<div><b><a class="opens" href="/{p["slug"]}/">{html.escape(p["title"])}</a></b><span>{html.escape(p["tagline"])}</span>'
            f'<p class="stores"><a class="store" href="{html.escape(p["link"]["url"])}">App Store</a>'
            f'<i>{html.escape(p["card_note"])}</i></p></div>\n</div>'
        )
    return (
        f'<a class="app" href="/{p["slug"]}/">\n'
        f'<img src="/{p["slug"]}/img/card.png" alt="" width="72" height="72">\n'
        f'<div><b>{html.escape(p["title"])}</b><span>{html.escape(p["tagline"])}</span>'
        f'<em>{html.escape(p["status"])} · see how it works</em></div>\n</a>'
    )


def make_card(src: Path, box: list, dest: Path) -> None:
    im = Image.open(src).convert("RGB").crop(tuple(box)).resize((144, 144), Image.LANCZOS)
    im.save(dest, optimize=True)


def place_picture(tag: str, src: Path, out: Path, first: bool) -> str:
    """One <img> from the README, made light: a still becomes WebP, a GIF becomes a short silent
    film (a tenth of the size), and both say their size so the page doesn't jump as they load."""
    name = re.search(r'src="img/([^"]+)"', tag).group(1)
    alt = re.search(r'alt="([^"]*)"', tag)
    alt = alt.group(1) if alt else ""
    wide = re.search(r'width="([^"]+)"', tag)
    wide = wide.group(1) if wide else "100%"
    wide = wide if wide.endswith("%") else f"{wide}px"
    im = Image.open(src / name)
    w, h = im.size
    size = f'width="{w}" height="{h}" style="width:{wide}"'
    stem = Path(name).stem
    if getattr(im, "n_frames", 1) > 1:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src / name), "-an", "-c:v", "libx264",
                        "-crf", "26", "-preset", "slow", "-threads", "1", "-pix_fmt", "yuv420p", "-fflags", "+bitexact",
                        "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-movflags", "+faststart",
                        str(out / f"{stem}.mp4")], check=True)
        im.seek(0)
        im.convert("RGB").save(out / f"{stem}.jpg", quality=80)
        return (f'<video class="clip" muted loop playsinline controls preload="none" poster="img/{stem}.jpg" {size} '
                f'aria-label="{alt}"><source src="img/{stem}.mp4" type="video/mp4"></video>')
    im.convert("RGBA" if "A" in im.getbands() else "RGB").save(out / f"{stem}.webp", quality=88, method=6)
    lazy = "" if first else 'loading="lazy" '
    img = f'<img {lazy}src="img/{stem}.webp" {size} alt="{alt}">'
    # A wide picture is small on a phone, so a tap opens it at full size.
    return f'<a href="img/{stem}.webp">{img}</a>'


def shots_html(p: dict, src: Path, out: Path) -> str:
    """The phone screens cut out of the wide picture, in a row that swipes on a phone."""
    return shots_row(p["shots"], src, out, "screen", "shots")


def strip_html(s: dict, src: Path, out: Path) -> str:
    """The same row, for a wide picture of several phones in the middle of a page. A tap opens a
    screen at full size."""
    return shots_row(s, src, out, Path(s["image"]).stem, "shots strip", link=True)


def shots_row(s: dict, src: Path, out: Path, stem: str, cls: str, link: bool = False) -> str:
    if not len(s["boxes"]) == len(s["captions"]) == len(s["alts"]):
        sys.exit(f"{s['image']}: boxes, captions and alts must be the same length")
    im = Image.open(src / s["image"]).convert("RGB")
    figs = []
    for n, (box, caption) in enumerate(zip(s["boxes"], s["captions"]), 1):
        shot = im.crop(tuple(box))
        shot.save(out / f"{stem}-{n}.webp", quality=90, method=6)
        pic = (f'<img src="img/{stem}-{n}.webp" width="{shot.width}" height="{shot.height}" '
               f'alt="{html.escape(s["alts"][n - 1])}">')
        if link:
            pic = f'<a href="img/{stem}-{n}.webp">{pic}</a>'
        figs.append(f'<figure>{pic}<figcaption>{html.escape(caption)}</figcaption></figure>')
    return f'\n<div class="{cls}" tabindex="0" role="group" aria-label="Screens from the app">\n' + "\n".join(figs) + "\n</div>"


def fold(body: str, sections: list) -> str:
    """Tuck the named sections (how it was built, for the curious) behind a tap."""
    for name in sections:
        body, n = re.subn(rf"<h2 id=\"[^\"]*\">{re.escape(name)}</h2>(.*?)(?=<h2|\Z)",
                          lambda m: f"<details><summary>{html.escape(name)}</summary>{m.group(1)}</details>\n", body, flags=re.S)
        if n != 1:
            sys.exit(f"section to fold not found: {name}")
    return body


def make_share(p: dict, src: Path, dest: Path) -> None:
    """The 1200x630 picture shown when someone shares the page: its name over its main picture."""
    s = Image.new("RGB", (1200, 630), "#24282b")
    d = ImageDraw.Draw(s)
    font = ImageFont.truetype(str(ROOT / "fonts/instrument-serif-latin.woff2"), 84)
    d.text((600, 88), p["title"], font=font, fill="#f3ead7", anchor="mm")
    im = Image.open(src)
    im.seek(getattr(im, "n_frames", 1) // 2)
    im = im.convert("RGB")
    im.thumbnail((1104, 400), Image.LANCZOS)
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.width - 1, im.height - 1), 14, fill=255)
    s.paste(im, ((1200 - im.width) // 2, 160 + (400 - im.height) // 2), mask)
    small = ImageFont.truetype(str(ROOT / "fonts/sora-latin.woff2"), 22)
    d.text((600, 596), "willtoforge.com", font=small, fill="#b9ad97", anchor="mm")
    s.save(dest, quality=86)


def snapshot() -> dict:
    """The built files as they were before this run, to tell which pages changed."""
    files = [ROOT / "index.html", ROOT / "sitemap.xml", *ROOT.glob("*/index.html")]
    return {str(f.relative_to(ROOT)): f.read_text(encoding="utf-8") for f in files if f.exists()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, help="folder holding clones of the public repos")
    args = ap.parse_args()
    cfg = json.loads((HERE / "projects.json").read_text(encoding="utf-8"))
    tmp = None
    src = args.src
    if src is None:
        tmp = tempfile.TemporaryDirectory()
        src = Path(tmp.name)
        for p in cfg["projects"]:
            subprocess.run(["git", "clone", "-q", "--depth", "1",
                            f"https://github.com/{p.get('owner', OWNER)}/{p['repo']}.git", str(src / p["repo"])],
                           check=True)
    today = datetime.date.today().isoformat()
    before = snapshot()
    for p in cfg["projects"]:
        repo_dir = src / p["repo"]
        _, body = load_readme(repo_dir, p.get("owner", OWNER))
        if p.get("hook"):  # shown under the title instead, so not a second time in the text
            line = f'**{p["hook"]}**\n'
            if line not in body:
                sys.exit(f"{p['repo']}: README does not have the opening line {line.strip()}")
            body = body.replace(line, "", 1)
        out = ROOT / p["slug"]
        if out.exists():
            shutil.rmtree(out)
        (out / "img").mkdir(parents=True)
        make_card(repo_dir / "images" / p["card"]["image"], p["card"]["box"], out / "img" / "card.png")
        body_html = render(body)
        tags = re.findall(r'<img [^>]*src="img/[^>]*>', body_html)
        lead = re.search(r'src="img/([^"]+)"', tags[0]).group(1)
        for s in p.get("strips", []):  # a wide picture of several phones becomes a row that swipes
            row = strip_html(s, repo_dir / "images", out / "img")
            body_html, n = re.subn(rf'<p align="center">\s*<img [^>]*src="img/{re.escape(s["image"])}"[^>]*>\s*</p>',
                                   lambda m: row, body_html)
            if n != 1:
                sys.exit(f"{p['repo']}: picture to split not found: {s['image']}")
        tags = [t for t in tags if t in body_html]
        for n, tag in enumerate(tags):
            body_html = body_html.replace(tag, place_picture(tag, repo_dir / "images", out / "img", n == 0), 1)
        shots = ""
        if p.get("shots"):  # the screens replace the wide picture, too small to read on a phone
            body_html = re.sub(r'<p align="center">\s*<a [^>]*><img [^>]*></a>\s*</p>', "", body_html, count=1)
            shots = shots_html(p, repo_dir / "images", out / "img")
            (out / "img" / f"{Path(lead).stem}.webp").unlink()
        body_html = fold(body_html, p.get("fold", []))
        make_share(p, repo_dir / "images" / lead, out / "img" / "share.jpg")
        (out / "index.html").write_text(page(p, body_html, shots), encoding="utf-8")
        print(f"built /{p['slug']}/")

    # Home page cards, between the markers. An entry with "section": "apps" is an app to
    # download (it keeps the no accounts, no tracking promise) and goes under Apps instead.
    # The "page not found" page shows the same Apps cards.
    for name, sections in (("index.html", ("projects", "apps")), ("404.html", ("apps",))):
        target = ROOT / name
        text = target.read_text(encoding="utf-8")
        for section in sections:
            cards = "\n".join(card_html(p) for p in cfg["projects"] if p.get("section", "projects") == section)
            text, n = re.subn(rf"<!-- {section}:start -->.*?<!-- {section}:end -->",
                              lambda m: f"<!-- {section}:start -->\n{cards}\n<!-- {section}:end -->",
                              text, flags=re.S)
            if n != 1:
                sys.exit(f"{name}: {section} markers not found")
        target.write_text(text, encoding="utf-8")

    # Sitemap: the home page, each project page, and the pages written by hand. A page keeps
    # its old date unless this run changed it (or, for a page written by hand, unless its
    # "lastmod" in projects.json moves on).
    old = dict(re.findall(r"<loc>(.*?)</loc><lastmod>(.*?)</lastmod>", before.get("sitemap.xml", "")))
    dates = {}
    for path in ["/"] + [f"/{p['slug']}/" for p in cfg["projects"]]:
        name = f"{path}index.html".lstrip("/")
        same = before.get(name) == (ROOT / name).read_text(encoding="utf-8")
        dates[path] = old.get(SITE + path, today) if same else today
    for h in cfg.get("pages", []):
        dates[h["path"]] = h["lastmod"]
    dates["/"] = max(dates["/"], cfg.get("home_lastmod", ""))
    rows = "\n".join(f"  <url><loc>{SITE}{u}</loc><lastmod>{d}</lastmod></url>" for u, d in dates.items())
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{rows}\n</urlset>\n", encoding="utf-8")
    if tmp:
        tmp.cleanup()


# Moving pictures play only while they are on screen, and stay still for anyone who has asked
# their phone or computer for less motion (the play button still works).
CLIPS_JS = """
<script>
if (!matchMedia("(prefers-reduced-motion: reduce)").matches && "IntersectionObserver" in window) {
  const seen = new IntersectionObserver(es => es.forEach(e => {
    const v = e.target;
    if (e.isIntersecting) { if (!v.dataset.stopped) v.play().catch(() => {}); }
    else if (!v.paused) { v.dataset.auto = 1; v.pause(); }
  }), { threshold: 0.4 });
  document.querySelectorAll("video.clip").forEach(v => {
    v.addEventListener("pause", () => { if (v.dataset.auto) delete v.dataset.auto; else v.dataset.stopped = 1; });
    v.addEventListener("play", () => { delete v.dataset.stopped; });
    seen.observe(v);
  });
}
</script>"""

TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{page_title} · WillToForge</title>
<meta name="description" content="{tagline}">
<link rel="canonical" href="{url}">
<link rel="icon" href="/img/icon-32.png" sizes="32x32">
<link rel="icon" href="/img/icon-192.png" sizes="192x192">
<link rel="apple-touch-icon" href="/img/icon-180.png">
<meta name="theme-color" content="#1b1e20">{banner}
<meta property="og:title" content="{title} · WillToForge">
<meta property="og:description" content="{tagline}">
<meta property="og:type" content="article">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{url}img/share.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{title}, with a picture from its page">
<meta name="twitter:card" content="summary_large_image">
<link rel="preload" href="/fonts/instrument-serif-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/sora-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/_projects/project.css">{schema}
</head>
<body>
<div class="wrap">
<nav><a href="/" class="home"><span class="ogham" aria-hidden="true">᚛ᚃᚑᚏᚌᚓ᚜</span>WillToForge</a><span class="crumb">{crumb}</span></nav>
<header>
<h1>{title}</h1>{hook}{tag_line}
<p class="status">{status}</p>{play}
</header>
<main>{shots}{film}
<article>
{body}
</article>{again}
</main>
<aside class="repo">
<p>The code is kept private. This page is also on GitHub at <a href="{repo}">{repo_short}</a>. All rights reserved.</p>
</aside>
<footer><span class="ogham" aria-hidden="true">᚛ᚃᚑᚏᚌᚓ᚜</span><a href="/">WillToForge</a> · <a href="/about/">About Will</a> · <a href="mailto:hello@willtoforge.com">hello@willtoforge.com</a></footer>
</div>{clips}
</body>
</html>
"""


if __name__ == "__main__":
    main()
