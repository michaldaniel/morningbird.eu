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
```

Requires [uv](https://docs.astral.sh/uv/); it installs the pinned Python and packages itself.

## How it fits together

| Path | What |
|---|---|
| `site.toml` | Site URL, analytics, deploy target |
| `templates/` | Jinja templates: the CV page, the privacy page, 404 |
| `static/assets/` | `site.css`, `site.js`, the monogram, self-hosted fonts |
| `src/cvsite/` | `build.py`, `serve.py`, `deploy.py`, `content.py` |

- **One blue ink:** the cover's sky blue and the deep blue inside share one hue.
- **Theme:** follows the system by default; the footer switch can pin light or dark on one device.
- **Analytics:** self-hosted Matomo, cookieless, Do Not Track honoured. Keep `templates/_analytics.html.j2` and the privacy copy in step.
- **Privacy guard:** the build fails, and deletes `dist/`, if any value from `cv.private.yaml` shows up in the output.
- **Deploys** go to `releases/<timestamp>/` on the server; `current` is switched atomically. Roll back by pointing `current` at an older release.

Fonts: Rokkitt, News Cycle and IBM Plex Serif, all under the SIL Open Font License.
