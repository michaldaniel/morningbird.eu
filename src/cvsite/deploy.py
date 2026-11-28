"""Build and publish the site to the server.

    uv run deploy --dry-run    # build and show what would be uploaded; changes nothing on the server
    uv run deploy              # upload a new release and switch it live

Each deploy uploads into <base>/releases/<timestamp>/ (unchanged files are hard-linked from the
current release), then repoints <base>/current at it in one atomic rename. Apache serves `current`,
so visitors never see a half-uploaded site. Roll back by repointing `current` at an older release.
"""
import argparse
import datetime as dt
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

from .build import build, settings

STAMP = "[0-9]" * 8 + "-" + "[0-9]" * 6   # shell glob for release folder names: YYYYMMDD-HHMMSS


def run(*cmd: str, check: bool = True) -> subprocess.CompletedProcess:
    print("$", " ".join(shlex.quote(c) for c in cmd))
    return subprocess.run(cmd, check=check)


def find_rsync() -> str:
    """macOS ships openrsync, which lacks options this script needs (e.g. --chmod). Require real rsync 3."""
    for candidate in ("/opt/homebrew/bin/rsync", "/usr/local/bin/rsync", shutil.which("rsync")):
        if not candidate or not Path(candidate).exists():
            continue
        version = subprocess.run([candidate, "--version"], capture_output=True, text=True).stdout
        if "openrsync" not in version and "version 3." in version:
            return candidate
    raise SystemExit("rsync 3 is required (macOS's built-in openrsync lacks needed options). Run: brew install rsync")


def ssh(host: str, script: str, check: bool = True) -> subprocess.CompletedProcess:
    return run("ssh", host, script, check=check)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build and publish the site.")
    parser.add_argument("--content", help="CV content folder (default ~/Personal/CV or $CV_CONTENT)")
    parser.add_argument("--dry-run", action="store_true", help="show the upload without changing the server")
    args = parser.parse_args()

    cfg = settings()["deploy"]
    host, base, keep = cfg["host"], cfg["base"].rstrip("/"), int(cfg["keep"])
    if keep < 1:
        raise SystemExit("site.toml [deploy] keep must be at least 1")
    if not base.startswith("/var/www/") or base.count("/") < 3:
        raise SystemExit(f"Refusing an unexpected deploy base: {base}")
    rsync = find_rsync()
    q = shlex.quote

    with tempfile.TemporaryDirectory(prefix="cvsite-deploy-") as tmp:
        # Deploys build into their own folder, so a concurrent `uv run build` can't touch the upload.
        out = build(args.content, Path(tmp) / "site", require_private=True)
        stamp = dt.datetime.now(dt.UTC).strftime("%Y%m%d-%H%M%S")
        release = f"{base}/releases/{stamp}"
        upload = [rsync, "-rlpt", "--delete", "--no-owner", "--no-group", "--chmod=D755,F644", "--exclude=.*",
                  f"--link-dest={base}/current/", f"{out}/", f"{host}:{release}/"]

        if args.dry_run:
            probe = ssh(host, f"test -d {q(base)}/releases && test -e {q(base)}/current", check=False)
            if probe.returncode != 0:
                files = sum(1 for f in out.rglob("*") if f.is_file())
                print(f"dry run: {base} has no releases yet; a first deploy would upload all {files} files")
            else:
                run(*upload[:1], "-n", "-i", *upload[1:-1], f"{host}:{base}/current/")
            print("dry run: nothing uploaded, nothing switched")
            return

        ssh(host, f"mkdir -p {q(base)}/releases && test ! -e {q(release)}")   # never reuse a live folder
        run(*upload)
        switch = (
            f"set -e; cd {q(base)}; "
            f"if [ -e current ] && [ ! -L current ]; then echo 'current exists and is not a symlink' >&2; exit 1; fi; "
            f"ln -sfn releases/{stamp} current.next && mv -T current.next current; "
            # prune: only timestamped releases, never the live one, keep the newest N
            f"live=$(readlink current); "
            f"ls -1d releases/{STAMP} 2>/dev/null | sort | grep -vx \"$live\" | head -n -{keep - 1} | xargs -r rm -rf"
        )
        ssh(host, switch)
        print(f"live: {release}")


if __name__ == "__main__":
    main()
