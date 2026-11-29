"""Build into .preview/, serve it on localhost, and rebuild when templates, styles or content change.

    uv run serve            # http://127.0.0.1:8000
"""
import argparse
import errno
import functools
import http.server
import importlib
import threading
import traceback

from watchfiles import watch

from . import build as builder, content
from .build import ROOT, build


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the site locally with rebuilds.")
    parser.add_argument("--content", help="CV content folder (default ~/Personal/CV or $CV_CONTENT)")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    out = ROOT / ".preview"   # its own folder: `uv run build` (dist/) never pulls the rug from a running preview
    build(args.content, out, drafts=True, analytics=False)
    folder = content.content_dir(args.content)

    def rebuild_on_change():
        for changes in watch(ROOT / "templates", ROOT / "static", ROOT / "src", ROOT / "site.toml", folder):
            try:
                # Pick up edits to the build code itself, not only templates and content.
                if any("/src/" in path for _, path in changes):
                    importlib.reload(content)
                    importlib.reload(builder)
                builder.build(args.content, out, drafts=True, analytics=False)
                print(f"rebuilt ({len(changes)} change{'s' if len(changes) != 1 else ''})", flush=True)
            except SystemExit as error:   # the private-data guard and missing content exit this way
                print(f"build failed: {error}", flush=True)
            except Exception:             # any other error: report it and keep watching
                print("build failed:", flush=True)
                traceback.print_exc()

    threading.Thread(target=rebuild_on_change, daemon=True).start()
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(out))
    try:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            raise
        raise SystemExit(f"Port {args.port} is already in use. Try: uv run serve --port {args.port + 1}")
    with server:
        print(f"serving http://127.0.0.1:{args.port}  (drafts: /drafts/)", flush=True)
        server.serve_forever()


if __name__ == "__main__":
    main()
