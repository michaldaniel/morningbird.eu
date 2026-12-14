"""Render the site into dist/ from the CV content folder.

    uv run build                     # content from ~/Personal/CV (or $CV_CONTENT)
    uv run build --content PATH --out PATH
"""
import argparse
import datetime as dt
import os
import subprocess
import sys
import hashlib
import html
import json
import re
import shutil
import tomllib
import unicodedata
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined, pass_context
from markupsafe import Markup, escape
from markdown_it import MarkdownIt

from . import content, email

ROOT = Path(__file__).resolve().parents[2]
PDF_NAME = "Michal-Daniel-CV.pdf"   # the public PDF offered for download on the site
MARKER = ".cvsite-build"   # marks a folder as build output, so --out never deletes anything else

# Words with an inner capital (dispoGas, TenneT, PostgreSQL, DigitalOcean) are names: never hyphenate them.
NAMES = re.compile(r"\b\w*[a-z][A-Z]\w*\b")


def protect_names(html: str) -> str:
    """Wrap product names in already-escaped HTML text (outside tags) in <span class="nh">."""
    return re.sub(r">([^<]+)<", lambda m: ">" + NAMES.sub(lambda n: f'<span class="nh">{n.group(0)}</span>', m.group(1)) + "<",
                  f">{html}<")[1:-1]


class MarginNotes:
    """Attaches each note to the first use of its phrase in the page's prose, in page order.

    The note goes inline, right after its term, so it is read in place without CSS and by screen
    readers; the stylesheet moves it into the margin beside its line."""

    def __init__(self, notes: list[dict]):
        self.pending = list(notes)
        self.count = 0

    def attach(self, text: str) -> str:
        """text is escaped HTML without tags. Returns it with this paragraph's notes attached."""
        found = []
        for note in self.pending:
            m = re.search(r"(?<!\w)" + re.escape(str(escape(note["phrase"]))) + r"(?!\w)", text)
            if m and not any(m.start() < f.end() and f.start() < m.end() for f, _ in found):
                found.append((m, note))
        found.sort(key=lambda f: f[0].start())
        numbered = []
        for m, note in found:                      # numbered in page order
            self.pending.remove(note)
            self.count += 1
            numbered.append((m, note, self.count))
        for m, note, n in reversed(numbered):      # spliced in from the end, so earlier offsets hold
            ident = f"mn-{n}"                       # n: the term's superscript (drawn by CSS) and the note's box
            text = (text[:m.start()]
                    + f'<span class="mn"><span class="mn-term" id="{ident}-t" data-n="{n}">{m.group(0)}</span>'
                    + f'<span class="mn-note" id="{ident}" role="note"><b><span class="mn-n" aria-hidden="true">{n}</span>{escape(note["title"])}</b> {escape(note["note"])}</span></span>'
                    + text[m.end():])
        return text

    def check(self) -> None:
        if self.pending:
            raise SystemExit("Margin notes whose phrase isn't on the page (copy/notes.yaml): "
                             + ", ".join(repr(n["phrase"]) for n in self.pending))


@pass_context
def prose(context, text) -> Markup:
    html = str(escape(text))
    notes = context.get("margin_notes")
    if notes is not None:
        html = notes.attach(html)
    return Markup(protect_names(html))

# Section order, numbering and labels: shared by the cover contents, the thumb tabs and the pages.
# The third value is the thumb tab's label, set vertically: short, so six tabs fit a laptop screen.
SECTIONS = [   # id, title[, a shorter name for the thumb tab]
    ("summary", "Summary"),
    ("strengths", "What I bring"),
    ("experience", "Experience"),
    ("project", "Selected project", "Project"),
    ("skills", "Skills"),
    ("education", "Education and more", "Education"),
]


def settings() -> dict:
    return tomllib.loads((ROOT / "site.toml").read_text(encoding="utf-8"))


def environment() -> Environment:
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), undefined=StrictUndefined,
                      trim_blocks=True, lstrip_blocks=True, autoescape=True)
    env.filters["month"] = content.month
    env.filters["prose"] = prose
    env.filters["email"] = email.protected
    env.filters["host"] = lambda url: re.sub(r"^https?://(www\.)?", "", url).rstrip("/")
    return env


def asset_version(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:10]


def profile_jsonld(cv: dict, site: dict) -> Markup:
    """The CV's public basics as schema.org Person data, so search engines can show a profile.
    No email: the address stays out of plain text everywhere."""
    b = cv["basics"]
    current = next((job for job in cv["work"] if not job.get("endDate")), None)
    person = {
        "@context": "https://schema.org",
        "@type": "Person",
        "name": b["name"],
        "jobTitle": b["label"],
        "description": b["headline"],
        "url": site["url"] + "/",
        "address": {"@type": "PostalAddress", "addressLocality": b["location"]["city"],
                    "addressCountry": b["location"]["country"]},
        "sameAs": [p["url"] for p in b["profiles"]],
        **({"worksFor": {"@type": "Organization", "name": current["name"]}} if current else {}),
        "alumniOf": [{"@type": "CollegeOrUniversity", "name": name}
                     for name in dict.fromkeys(e["institution"] for e in cv["education"])],
    }
    # "</" can't end the script element early
    return Markup(json.dumps(person, ensure_ascii=False, indent=1).replace("</", "<\\/"))


def privacy_html(folder: Path, address: str) -> str:
    text = (folder / "copy" / "privacy.md").read_text(encoding="utf-8")
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)          # drop editor notes
    text = re.sub(r"^# .*\n", "", text, count=1, flags=re.M)    # the page template sets the title
    html = MarkdownIt("commonmark", {"typographer": True}).enable("replacements").enable("smartquotes").render(text)
    return email.protect_in_html(protect_names(html), address)


TYPOGRAPHY = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-", "\u00a0": " "})


def normal(text: str) -> str:
    """Compare text the way a reader sees it: entities decoded, tags gone, typography and spacing flattened."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(text)))
    text = unicodedata.normalize("NFC", text).translate(TYPOGRAPHY)
    return re.sub(r"\s+", " ", text).casefold()


def digit_runs(text: str) -> str:
    """Join digits separated only by spaces, dots, dashes, slashes or brackets: 600-100 200 -> 600100200."""
    return re.sub(r"(?<=\d)[\s.\-/()]+(?=\d)", "", text)


def check_no_private_data(out: Path, folder: Path) -> None:
    """Fail the build, and delete its output, if any value from cv.private.yaml reached the public files."""
    secrets = content.private_values(folder)
    plain = {s: normal(s) for s in secrets}
    numbers = set()
    for s in secrets:
        digits = re.sub(r"\D", "", s)
        if len(digits) >= 7:
            numbers.add(digits[-9:])
            iso = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s.strip())
            if iso:                                    # dates also written day-first: 29.06.1992
                numbers.add(iso[3] + iso[2] + iso[1])
    leaks = []
    for file in out.rglob("*"):
        if not file.is_file():
            continue
        if file.suffix == ".pdf":   # PDF text is compressed inside the file: extract it first
            raw = subprocess.run(["pdftotext", str(file), "-"], capture_output=True, text=True, check=True).stdout
        else:
            raw = file.read_bytes().decode("utf-8", errors="ignore")
        text = normal(raw)
        hits = [s for s, n in plain.items() if n and n in text]
        if file.suffix not in {".woff2", ".png", ".jpg", ".ico"}:   # digit matching only in text files
            runs = digit_runs(text)
            hits += [f"…{n[-3:]}" for n in numbers if n in runs]
        leaks += [f"{file.relative_to(out)}: a value starting \"{h[:3]}\"" for h in hits]
    if leaks:
        shutil.rmtree(out)
        raise SystemExit("Private data found in the public build, output deleted:\n  " + "\n  ".join(leaks))


def check_no_plain_email(out: Path, address: str) -> None:
    """Published files must not carry the email address as text (pages, feeds, the public PDF)."""
    found = []
    for file in out.rglob("*"):
        if not file.is_file() or file.suffix in {".woff2", ".png", ".jpg", ".ico"}:
            continue
        if file.suffix == ".pdf":
            text = subprocess.run(["pdftotext", str(file), "-"], capture_output=True, text=True, check=True).stdout
            text += subprocess.run(["strings", str(file)], capture_output=True, text=True).stdout   # link targets
        else:
            text = html.unescape(file.read_bytes().decode("utf-8", errors="ignore"))
        if address.casefold() in text.casefold():
            found.append(str(file.relative_to(out)))
    if found:
        shutil.rmtree(out)
        raise SystemExit("The email address appears as plain text in: " + ", ".join(found))


def build(content_path: str | None = None, out: Path | None = None, today: dt.date | None = None,
          drafts: bool = False, require_private: bool = False, analytics: bool = True) -> Path:
    folder = content.content_dir(content_path)
    out = (out or ROOT / "dist").resolve()
    if out.exists() and any(out.iterdir()) and not (out / MARKER).exists():
        raise SystemExit(f"Refusing to replace {out}: it isn't a previous build output (no {MARKER}).")
    if not (folder / "cv.private.yaml").is_file():
        if require_private:
            raise SystemExit(f"No cv.private.yaml in {folder}: the private-data guard can't run, so no deploy.")
        print(f"warning: no cv.private.yaml in {folder}; the private-data guard has nothing to check")
    today = today or dt.date.today()
    site = settings()
    cv = content.load(folder, private=False, today=today)

    # Build next to the output and swap it in when complete, so a server never sees a half-built site.
    work = out.parent / f".{out.name}.building"
    if work.exists():
        shutil.rmtree(work)
    shutil.copytree(ROOT / "static", work, ignore=shutil.ignore_patterns(".*"))   # no .DS_Store and friends
    (work / MARKER).write_text("cvsite build output\n", encoding="utf-8")

    env = environment()
    common = {
        "cv": cv,
        "site": site,
        "pdf_name": PDF_NAME,
        "analytics": analytics,   # local previews don't report to the real Matomo
        "sections": [{"id": sid, "num": f"{i}.0", "n": i, "title": title, "tab": (tab or [title])[0]} for i, (sid, title, *tab) in enumerate(SECTIONS, 1)],
        "rev": today.strftime("%Y-%m"),
        "rev_label": f"{content.MONTHS[today.month - 1]} {today.year}",
        "css_v": asset_version(ROOT / "static" / "assets" / "site.css"),
        "js_v": asset_version(ROOT / "static" / "assets" / "site.js"),
        "theme_v": asset_version(ROOT / "static" / "assets" / "theme.js"),
        "mark_v": asset_version(ROOT / "static" / "assets" / "mark.svg"),
        "touch_v": asset_version(ROOT / "static" / "apple-touch-icon.png"),
        "og_v": asset_version(ROOT / "static" / "assets" / "og-card.jpg"),
        "analytics_v": asset_version(ROOT / "static" / "assets" / "analytics.js"),
    }
    notes = MarginNotes(content.margin_notes(folder))   # the CV page only; the PDF has none
    pages = {
        "index.html": ("index.html.j2", {"canonical": site["url"] + "/", "margin_notes": notes,
                                         "profile": profile_jsonld(cv, site)}),
        "privacy/index.html": ("privacy.html.j2", {"canonical": site["url"] + "/privacy/", "body": privacy_html(folder, cv["basics"]["email"])}),
        "404.html": ("404.html.j2", {"canonical": None}),
    }
    for path, (template, extra) in pages.items():
        target = work / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(env.get_template(template).render(**common, **extra), encoding="utf-8")
    notes.check()

    # Design drafts (templates/drafts/*.j2): only for local previews, never in a deployable build.
    if drafts:
        for template in sorted((ROOT / "templates" / "drafts").glob("*.html.j2")):
            target = work / "drafts" / template.name.removesuffix(".j2")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(env.get_template(f"drafts/{template.name}").render(**common, canonical=None), encoding="utf-8")

    # The public PDF, rendered from the same content (in a subprocess: WeasyPrint needs Homebrew's libraries)
    env_pdf = dict(os.environ, DYLD_FALLBACK_LIBRARY_PATH=os.environ.get("DYLD_FALLBACK_LIBRARY_PATH", "/opt/homebrew/lib"))
    cmd = [sys.executable, "-m", "cvsite.pdf", "--out", str(work / PDF_NAME)] + (["--content", str(folder)])
    result = subprocess.run(cmd, env=env_pdf, capture_output=True, text=True)
    if result.returncode != 0:
        shutil.rmtree(work)
        raise SystemExit("PDF failed: " + (result.stderr.strip().splitlines() or ["unknown error"])[-1])

    # The PDF stays out of search results: robots.txt here, an X-Robots-Tag header on the server, nofollow on the link
    (work / "robots.txt").write_text(f"User-agent: *\nDisallow: /{PDF_NAME}\nAllow: /\nSitemap: {site['url']}/sitemap.xml\n", encoding="utf-8")
    (work / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"  <url><loc>{site['url']}/</loc><lastmod>{today.isoformat()}</lastmod></url>\n"
        f"  <url><loc>{site['url']}/privacy/</loc><lastmod>{today.isoformat()}</lastmod></url>\n"
        "</urlset>\n", encoding="utf-8")

    check_no_private_data(work, folder)
    check_no_plain_email(work, cv["basics"]["email"])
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
