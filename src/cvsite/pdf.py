"""Render the CV as PDF: a public version and a private one (with phone, address and consent clause).

    uv run pdf                 # both, into <content>/build/
    uv run pdf --public        # only the public one

The private PDF is written only into the content folder (outside this repo), never into dist/.
"""
import argparse
import datetime as dt
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


from markupsafe import Markup, escape

from . import content, email
from .build import ROOT, environment, normal, digit_runs, settings

HOMEBREW_LIB = "/opt/homebrew/lib"


def ensure_libraries() -> None:
    """WeasyPrint needs Pango from Homebrew; macOS only finds it if the library path is set at launch."""
    if sys.platform == "darwin" and HOMEBREW_LIB not in os.environ.get("DYLD_FALLBACK_LIBRARY_PATH", ""):
        env = dict(os.environ, DYLD_FALLBACK_LIBRARY_PATH=HOMEBREW_LIB)
        os.execve(sys.executable, [sys.executable, "-m", "cvsite.pdf", *sys.argv[1:]], env)


def pdf_text(path: Path) -> str:
    if not shutil.which("pdftotext"):
        raise SystemExit("pdftotext (poppler) is needed to check the public PDF. Run: brew install poppler")
    return subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=True).stdout


def check_pdf(path: Path, folder: Path) -> None:
    """The public PDF must not contain any value from cv.private.yaml (text is compressed inside the file)."""
    text = normal(pdf_text(path))
    runs = digit_runs(text)
    for secret in content.private_values(folder):
        digits = "".join(ch for ch in secret if ch.isdigit())
        if normal(secret) in text or (len(digits) >= 7 and digits[-9:] in runs):
            path.unlink()
            raise SystemExit(f"Private data found in the public PDF (a value starting \"{secret[:3]}\"); file deleted.")


def render(private: bool, folder: Path, out: Path, today: dt.date) -> Path:
    from weasyprint import HTML   # imported late: needs the library path set first

    cv = content.load(folder, private=private, today=today)
    env = environment()
    # Keep slash-joined terms (Java/Spring, S/MIME, AS4/ebMS) on one line
    env.filters["nobr"] = lambda text: Markup(re.sub(r"(\S+/\S+)", r'<span class="nw">\1</span>', str(escape(text))))
    env.filters["email_outline"] = lambda address: Markup(email.outline_svg(address, "text", fill="#555"))   # WeasyPrint ignores currentColor here
    html = env.get_template("pdf/cv.html.j2").render(cv=cv, site=settings(), private=private)
    out.parent.mkdir(parents=True, exist_ok=True)
    HTML(string=html, base_url=str(ROOT / "templates" / "pdf" / "cv.html")).write_pdf(out)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Render the CV as PDF.")
    parser.add_argument("--content", help="CV content folder (default ~/Personal/CV or $CV_CONTENT)")
    parser.add_argument("--public", action="store_true", help="only the public PDF")
    parser.add_argument("--out", type=Path, help="write only the public PDF, to this path (used by the site build)")
    args = parser.parse_args()
    ensure_libraries()

    folder = content.content_dir(args.content)
    today = dt.date.today()
    build_dir = folder / "build"

    if args.out:
        check_pdf(render(False, folder, args.out, today), folder)
        return

    public = render(False, folder, build_dir / "Michal-Daniel-CV.pdf", today)
    check_pdf(public, folder)
    print(f"public:  {public}")
    if not args.public:
        if not (folder / "cv.private.yaml").is_file():
            raise SystemExit(f"No cv.private.yaml in {folder}: can't make the private PDF.")
        private = render(True, folder, build_dir / "Michal-Daniel-CV-private.pdf", today)
        print(f"private: {private}")


if __name__ == "__main__":
    main()
