"""Render the site into dist/ from the CV content folder.

    uv run build                     # content from ~/Personal/CV (or $CV_CONTENT)
    uv run build --content PATH --out PATH
"""
import argparse
import datetime as dt
import hashlib
import re
import shutil
import tomllib
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup, escape
from markdown_it import MarkdownIt

from . import content

ROOT = Path(__file__).resolve().parents[2]

# Words with an inner capital (dispoGas, TenneT, PostgreSQL, DigitalOcean) are names: never hyphenate them.
NAMES = re.compile(r"\b\w*[a-z][A-Z]\w*\b")


def protect_names(html: str) -> str:
    """Wrap product names in already-escaped HTML text (outside tags) in <span class="nh">."""
    return re.sub(r">([^<]+)<", lambda m: ">" + NAMES.sub(lambda n: f'<span class="nh">{n.group(0)}</span>', m.group(1)) + "<",
                  f">{html}<")[1:-1]


def prose(text) -> Markup:
    return Markup(protect_names(str(escape(text))))

# Section order, numbering and labels: shared by the cover contents, the thumb tabs and the pages.
SECTIONS = [
    ("summary", "Summary"),
    ("strengths", "What I bring"),
    ("experience", "Experience"),
    ("project", "Selected project"),
    ("skills", "Skills"),
    ("education", "Education"),
]


def settings() -> dict:
    return tomllib.loads((ROOT / "site.toml").read_text(encoding="utf-8"))


def environment() -> Environment:
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), undefined=StrictUndefined,
                      trim_blocks=True, lstrip_blocks=True, autoescape=True)
    env.filters["month"] = content.month
    env.filters["prose"] = prose
    env.filters["host"] = lambda url: re.sub(r"^https?://(www\.)?", "", url).rstrip("/")
    return env


def asset_version(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def privacy_html(folder: Path) -> str:
    text = (folder / "copy" / "privacy.md").read_text(encoding="utf-8")
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)          # drop editor notes
    text = re.sub(r"^# .*\n", "", text, count=1, flags=re.M)    # the page template sets the title
    html = MarkdownIt("commonmark", {"typographer": True}).enable("replacements").enable("smartquotes").render(text)
    return protect_names(html)


def check_no_private_data(out: Path, folder: Path) -> None:
    """Fail the build if any value from cv.private.yaml reached the public output."""
    secrets = content.private_values(folder)
    leaks = []
    for file in out.rglob("*"):
        if file.is_file() and file.suffix in {".html", ".css", ".js", ".txt", ".xml", ".json", ".svg"}:
            text = file.read_text(encoding="utf-8", errors="ignore")
            leaks += [f"{file.relative_to(out)}: a value starting \"{s[:3]}\"" for s in secrets if s in text]
    if leaks:
        shutil.rmtree(out)
        raise SystemExit("Private data found in the public build, output deleted:\n  " + "\n  ".join(leaks))


def build(content_path: str | None = None, out: Path | None = None, today: dt.date | None = None,
          drafts: bool = False) -> Path:
    folder = content.content_dir(content_path)
    out = out or ROOT / "dist"
    today = today or dt.date.today()
    site = settings()
    cv = content.load(folder, private=False, today=today)

    # Build next to the output and swap it in when complete, so a server never sees a half-built site.
    work = out.parent / f".{out.name}.building"
    if work.exists():
        shutil.rmtree(work)
    shutil.copytree(ROOT / "static", work)

    env = environment()
    common = {
        "cv": cv,
        "site": site,
        "sections": [{"id": sid, "num": f"{i}.0", "n": i, "title": title} for i, (sid, title) in enumerate(SECTIONS, 1)],
        "rev": today.strftime("%Y-%m"),
        "rev_label": f"{content.MONTHS[today.month - 1]} {today.year}",
        "css_v": asset_version(ROOT / "static" / "assets" / "site.css"),
        "js_v": asset_version(ROOT / "static" / "assets" / "site.js"),
    }
    pages = {
        "index.html": ("index.html.j2", {"canonical": site["url"] + "/"}),
        "privacy/index.html": ("privacy.html.j2", {"canonical": site["url"] + "/privacy/", "body": privacy_html(folder)}),
        "404.html": ("404.html.j2", {"canonical": None}),
    }
    for path, (template, extra) in pages.items():
        target = work / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(env.get_template(template).render(**common, **extra), encoding="utf-8")

    # Design drafts (templates/drafts/*.j2): only for local previews, never in a deployable build.
    if drafts:
        for template in sorted((ROOT / "templates" / "drafts").glob("*.html.j2")):
            target = work / "drafts" / template.name.removesuffix(".j2")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(env.get_template(f"drafts/{template.name}").render(**common, canonical=None), encoding="utf-8")

    (work / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {site['url']}/sitemap.xml\n", encoding="utf-8")
    (work / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"  <url><loc>{site['url']}/</loc><lastmod>{today.isoformat()}</lastmod></url>\n"
        f"  <url><loc>{site['url']}/privacy/</loc><lastmod>{today.isoformat()}</lastmod></url>\n"
        "</urlset>\n", encoding="utf-8")

    check_no_private_data(work, folder)
    if out.exists():
        old = out.parent / f".{out.name}.old"
        if old.exists():
            shutil.rmtree(old)
        out.rename(old)
        work.rename(out)
        shutil.rmtree(old)
    else:
        work.rename(out)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the site into dist/.")
    parser.add_argument("--content", help="CV content folder (default ~/Personal/CV or $CV_CONTENT)")
    parser.add_argument("--out", type=Path, help="output folder (default dist/)")
    args = parser.parse_args()
    out = build(args.content, args.out)
    files = sum(1 for f in out.rglob("*") if f.is_file())
    print(f"built {files} files into {out}")


if __name__ == "__main__":
    main()
