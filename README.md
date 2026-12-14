# michaldaniel.eu

A one-page CV styled as a 1960s reference manual, generated from structured data.

This repo holds the code: templates, styles, fonts and the build and deploy scripts. The content
(`cv.yaml`, the privacy copy, and the private details for the private PDF) lives outside it, in
`~/Personal/CV` by default. Point elsewhere with `--content PATH` or `CV_CONTENT=PATH`.

## Commands

```bash
uv run build              # render dist/
uv run serve              # http://127.0.0.1:8000, rebuilds on every change
uv run deploy --dry-run   # build and show what would be uploaded
uv run deploy             # upload a new release and switch it live
uv run pdf                # public + private PDF CV into <content>/build/ (private never goes to dist/)
```

Requires [uv](https://docs.astral.sh/uv/); it installs the pinned Python and packages itself. Deploys need rsync 3 (`brew install rsync`); PDFs need Pango and poppler from Homebrew.

## How it fits together

| Path | What |
|---|---|
| `site.toml` | Site URL, analytics, deploy target |
| `templates/` | Jinja templates: the CV page, the privacy page, 404 |
| `static/assets/` | `site.css`, `site.js`, the monogram, self-hosted fonts |
| `templates/pdf/` | The PDF CV: plain one-column A4 template and its stylesheet (serif only) |
| `src/cvsite/` | `build.py`, `serve.py`, `deploy.py`, `pdf.py`, `content.py` |

- **One blue ink:** the cover's sky blue and the deep blue inside share one hue.
- **Theme:** follows the system by default; the footer switch can pin light or dark on one device.
- **Analytics:** self-hosted Matomo, cookieless, Do Not Track honoured. Keep `templates/_analytics.html.j2` and the privacy copy in step.
- **Margin notes:** `<content>/copy/notes.yaml` explains domain terms beside the text (website only, not the PDF). Each note attaches to the first use of its phrase in the CV's prose; the build fails if a phrase is no longer on the page. Wide screens show notes in the right margin, lit while their line passes mid-screen; narrower screens open a note when its term is tapped.
- **Privacy guard:** the build fails, and deletes `dist/`, if any value from `cv.private.yaml` shows up in the output.
- **Link preview card:** `static/assets/og-card.jpg` (the `og:image` for LinkedIn and others) is drawn by `templates/drafts/og-card.html.j2` and rendered by hand. Re-render it when the name, title or headline changes, with `uv run serve` running:
  ```bash
  "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge" --headless=new --hide-scrollbars --force-device-scale-factor=2 --window-size=1200,627 --screenshot=/tmp/og-card.png http://127.0.0.1:8000/drafts/og-card.html
  magick /tmp/og-card.png -strip -quality 84 -sampling-factor 4:2:0 static/assets/og-card.jpg
  ```
- **Deploys** go to `releases/<timestamp>/` on the server; `current` is switched atomically. Roll back by pointing `current` at an older release.

Fonts: Rokkitt, News Cycle and IBM Plex Serif, all under the SIL Open Font License.
