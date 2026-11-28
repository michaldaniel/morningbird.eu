"""Build and publish the site to the server.

    uv run deploy --dry-run    # build and show what would be uploaded, change nothing
    uv run deploy              # upload a new release and switch it live

Each deploy uploads into <base>/releases/<timestamp>/ (unchanged files are hard-linked from the
current release), then repoints <base>/current at it in one atomic rename. Apache serves `current`,
so visitors never see a half-uploaded site. Rolling back is repointing `current` at an older release.
"""
import argparse
import datetime as dt
import shlex
import subprocess

from .build import ROOT, build, settings


def run(*cmd: str) -> None:
    print("$", " ".join(shlex.quote(c) for c in cmd))
    subprocess.run(cmd, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build and publish the site.")
    parser.add_argument("--content", help="CV content folder (default ~/Personal/CV or $CV_CONTENT)")
    parser.add_argument("--dry-run", action="store_true", help="show the upload without changing the server")
    args = parser.parse_args()

    cfg = settings()["deploy"]
    host, base, keep = cfg["host"], cfg["base"].rstrip("/"), int(cfg["keep"])
    out = build(args.content, ROOT / "dist")          # fails here if private data leaked into dist/

    stamp = dt.datetime.now(dt.UTC).strftime("%Y%m%d-%H%M%S")
    release = f"{base}/releases/{stamp}"
    rsync = ["rsync", "-a", "--delete", "--chmod=D755,F644", f"--link-dest={base}/current/", f"{out}/", f"{host}:{release}/"]

    if args.dry_run:
        run("ssh", host, f"mkdir -p {shlex.quote(base)}/releases")
        run(*rsync[:1], "-n", "-i", *rsync[1:])
        print("dry run: nothing uploaded, nothing switched")
        return

    run("ssh", host, f"mkdir -p {shlex.quote(base)}/releases")
    run(*rsync)
    switch = (
        f"cd {shlex.quote(base)} && ln -sfn releases/{stamp} current.next && mv -T current.next current"
        f" && ls -1d releases/*/ | sort | head -n -{keep} | xargs -r rm -rf"
    )
    run("ssh", host, switch)
    print(f"live: {release}")


if __name__ == "__main__":
    main()
