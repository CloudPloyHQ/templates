#!/usr/bin/env python3
"""Finds newer upstream releases for the images in images.txt and opens one PR per image.

  scripts/bump.py plan        print the updates found, as JSON (needs crane)
  scripts/bump.py run         plan, then one branch + PR per update (needs git, gh, crane)
  scripts/bump.py check       images.txt is well formed, template files use pinned lines, every
                              source digest exists upstream (needs crane)
  scripts/bump.py selftest    the version rules, no network

What counts as newer, for tags with 3 or more numbers (2.49.6, v3.7.19, 2026.11.0):
  same first number  -> PR "bump", never merged by the workflow
  higher first number -> draft PR "major", flagged for review
Tags with 1 or 2 numbers or none (postgres:17, mysql:8.4, valkey:8, ubuntu:noble) are series tags:
only the digest behind the same tag is refreshed (the upstream patch releases). A newer series is
never proposed. Only tags shaped exactly like the current one count (same text before and after the
number), so betas, rc and -alpine variants are ignored. A bump is skipped unless the new image has
every linux architecture the pinned one has.
"""
import json
import os
import re
import subprocess
import sys

# name -> why it is not bumped here
SKIP = {
    "nixpacks": "fixed by the Nixpacks release brain ships",
    "eclipse-temurin": "fixed tags that Nixpacks hard-codes",
    "railpack-frontend": "bumped together with brain's RAILPACK_VERSION",
    "railpack-builder": "bumped together with brain's RAILPACK_VERSION",
    "railpack-runtime": "bumped together with brain's RAILPACK_VERSION",
    "excalidraw": "upstream publishes only latest; named by hand",
    "searxng": "tag ends in a commit hash",
}
MAX_PRS = 10
DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
TAG = re.compile(r"^(?P<pre>[^0-9]*)(?P<ver>\d+(?:\.\d+)*)(?P<suf>.*)$")
SAFE_TAG = re.compile(r"^[A-Za-z0-9._-]+$")
PINNED = re.compile(r"\{\{registry\}\}/([a-z0-9._-]+:[A-Za-z0-9._-]+)@(sha256:[0-9a-f]{64})")


def parse_tag(tag):
    m = TAG.match(tag)
    if not m:
        return None
    return m["pre"], tuple(int(x) for x in m["ver"].split(".")), m["suf"]


def pick(tag, tags):
    """(best tag with the same first number, best tag with a higher one), None when absent."""
    cur = parse_tag(tag)
    if not cur or len(cur[1]) < 3:
        return None, None
    same = major = None
    for t in tags:
        p = parse_tag(t)
        if not p or p[0] != cur[0] or p[2] != cur[2] or len(p[1]) != len(cur[1]) or p[1] <= cur[1]:
            continue
        if p[1][0] == cur[1][0]:
            if same is None or p[1] > parse_tag(same)[1]:
                same = t
        elif major is None or p[1] > parse_tag(major)[1]:
            major = t
    return same, major


def crane(*args):
    r = subprocess.run(["crane", *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def platforms(ref):
    m = crane("manifest", ref)
    if not m:
        return set()
    return {
        f"{x['platform']['os']}/{x['platform']['architecture']}"
        for x in json.loads(m).get("manifests", [])
        if x.get("platform", {}).get("os") not in (None, "unknown")
    }


def entries(path="images.txt"):
    for line in open(path):
        line = line.strip()
        if line and not line.startswith("#"):
            target, source = line.split()
            ref, digest = source.split("@")
            repo, tag = ref.rsplit(":", 1)
            yield target, repo, tag, digest


def plan():
    updates = []
    for target, repo, tag, digest in entries():
        name, _ = target.split(":", 1)
        if name in SKIP:
            continue
        cands = []  # (kind, new tag)
        if len(parse_tag(tag)[1] if parse_tag(tag) else ()) >= 3:
            same, major = pick(tag, (crane("ls", repo) or "").split("\n"))
            cands += [(k, t) for k, t in (("bump", same), ("major", major)) if t]
        else:
            cands.append(("refresh", tag))
        for kind, new in cands:
            new_digest = crane("digest", f"{repo}:{new}")
            if not new_digest or not DIGEST.match(new_digest) or new_digest == digest:
                continue
            if not SAFE_TAG.match(new):
                continue
            old_p, new_p = platforms(f"{repo}@{digest}"), platforms(f"{repo}@{new_digest}")
            lost = {p for p in old_p - new_p if p in ("linux/amd64", "linux/arm64")}
            if lost:
                print(f"skip {name}:{new}: lost {sorted(lost)}", file=sys.stderr)
                continue
            updates.append(dict(name=name, repo=repo, kind=kind, old_tag=tag, new_tag=new,
                                old_digest=digest, new_digest=new_digest,
                                platforms=sorted(new_p)))
    return updates


def tracked_files():
    out = subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=True).stdout
    return [f for f in out.split("\n") if f and f not in ("images.txt", "scripts/bump.py")]


def apply(u):
    """Rewrites images.txt and the template files that pin the old image. Returns the files."""
    old_ref = f"{u['name']}:{u['old_tag']}@{u['old_digest']}"
    new_ref = f"{u['name']}:{u['new_tag']}@{u['new_digest']}"
    changed = []
    text = open("images.txt").read()
    old_line = f"{u['name']}:{u['old_tag']} {u['repo']}:{u['old_tag']}@{u['old_digest']}"
    assert text.count(old_line) == 1, f"{old_line} not found in images.txt"
    text = text.replace(old_line, f"{u['name']}:{u['new_tag']} {u['repo']}:{u['new_tag']}@{u['new_digest']}")
    open("images.txt", "w").write(text)
    changed.append("images.txt")
    for f in tracked_files():
        try:
            t = open(f).read()
        except (UnicodeDecodeError, IsADirectoryError):
            continue
        if old_ref in t:
            open(f, "w").write(t.replace(old_ref, new_ref))
            changed.append(f)
    # The app's README names the version in prose (`n8nio/n8n:2.49.6`).
    for d in {os.path.dirname(f) for f in changed[1:]}:
        readme = os.path.join(d, "README.md")
        if u["old_tag"] != u["new_tag"] and os.path.exists(readme):
            t = open(readme).read()
            if f":{u['old_tag']}`" in t:
                open(readme, "w").write(t.replace(f":{u['old_tag']}`", f":{u['new_tag']}`"))
                changed.append(readme)
    return changed


def body(u, files):
    n = u["name"]
    sync = (
        f"After merge: wait for the Mirror images run on main to succeed, then in brain run "
        f"`scripts/sync-templates.sh <merge sha>`"
    )
    pin = f"{n}:{u['old_tag']}@{u['old_digest']}"
    new = f"{n}:{u['new_tag']}@{u['new_digest']}"
    lines = [
        f"{u['kind']}: {n} {u['old_tag']} -> {u['new_tag']} ({u['repo']})",
        "",
        f"- old digest `{u['old_digest']}`",
        f"- new digest `{u['new_digest']}`",
        f"- platforms {', '.join(u['platforms']) or 'single manifest'} (every linux/amd64 and linux/arm64 the old one has)",
        f"- files: {', '.join(files)}",
        "",
        sync + ". If `git grep -n " + u["old_digest"][:19] + "` finds a pin outside `src/recipes` "
        "(a Rust constant), replace it with the same sed in that PR:",
        "",
        "```",
        f"git grep -lF '{pin}' src tests | xargs sed -i.bak 's|{pin}|{new}|g'",
        "```",
        "",
        "The workflow never merges this PR. Run the new image before merging (a template deploy "
        "on a test team, or `docker run`).",
    ]
    if u["kind"] == "major":
        lines += ["", "MAJOR release: draft PR. Read the upstream release notes and migration "
                  "steps first; a data or config change may need a template change."]
    return "\n".join(lines)


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True)


def run():
    updates = plan()
    print(json.dumps(updates, indent=1))
    base = git("rev-parse", "HEAD").stdout.strip()
    opened = 0
    for u in updates:
        if opened >= MAX_PRS:
            print("limit reached; the rest waits for the next run")
            break
        suffix = "" if u["kind"] != "refresh" else "-" + u["new_digest"][7:19]
        branch = f"bump/{u['name']}-{u['new_tag']}{suffix}"
        if git("ls-remote", "--heads", "origin", branch).stdout.strip():
            print(f"{branch} exists (open, merged or closed on purpose); skipping")
            continue
        git("switch", "-C", branch, base)
        files = apply(u)
        title = f"bump{'(major)' if u['kind'] == 'major' else ''}: {u['name']} {u['old_tag']} -> {u['new_tag']}"
        if u["kind"] == "refresh":
            title = f"bump: {u['name']}:{u['new_tag']} new digest {u['new_digest'][7:19]}"
        for cmd in (
            ["add", "-A"],
            ["-c", "user.name=github-actions[bot]", "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
             "commit", "-q", "-m", title],
            ["push", "-q", "origin", branch],
        ):
            r = git(*cmd)
            if r.returncode:
                sys.exit(r.stderr)
        pr = ["gh", "pr", "create", "--base", "main", "--head", branch, "--title", title,
              "--body", body(u, files)] + (["--draft"] if u["kind"] == "major" else [])
        r = subprocess.run(pr, capture_output=True, text=True)
        if r.returncode:
            sys.exit(r.stderr)
        print(r.stdout.strip())
        # A PR opened with GITHUB_TOKEN starts no workflow, but a dispatch does; its check
        # run lands on the branch head and shows in the PR's checks.
        subprocess.run(["gh", "workflow", "run", "check.yml", "--ref", branch], check=True)
        opened += 1
    git("switch", "--detach", base)


def check():
    bad = []
    pins = {}
    for target, repo, tag, digest in entries():
        if not DIGEST.match(digest):
            bad.append(f"{target}: not pinned by digest")
        pins[target] = digest
    for f in tracked_files():
        try:
            t = open(f).read()
        except (UnicodeDecodeError, IsADirectoryError):
            continue
        for ref, digest in PINNED.findall(t):
            if pins.get(ref) != digest:
                bad.append(f"{f}: {ref}@{digest} is not the digest in images.txt ({pins.get(ref)})")
    for target, repo, tag, digest in entries():
        if crane("digest", f"{repo}@{digest}") != digest:
            bad.append(f"{target}: {repo}@{digest} does not exist upstream")
    print("\n".join(bad) or "images.txt and the template files agree, every source digest exists")
    sys.exit(1 if bad else 0)


def selftest():
    tags = ["2.49.6", "2.49.7", "2.50.0", "2.50.0-beta.1", "3.0.0", "3.1.0", "2.49", "latest", "next"]
    assert pick("2.49.6", tags) == ("2.50.0", "3.1.0")
    assert pick("2.50.0", tags) == (None, "3.1.0")
    assert pick("v3.7.19", ["v3.7.20", "v3.8.0", "v4.0.0", "v3.7.20-rc1", "3.9.0"]) == ("v3.8.0", "v4.0.0")
    assert pick("2.5.12-slim", ["2.5.13-slim", "2.5.13", "2.6.0-beta.1-slim"]) == ("2.5.13-slim", None)
    assert pick("cli-2.12.0-php8.4", ["cli-2.12.1-php8.4", "cli-2.12.1-php8.3", "2.12.1-php8.4"]) == ("cli-2.12.1-php8.4", None)
    assert pick("v0.65.7.3", ["v0.65.8.0", "v0.66.1.2", "v1.0.0.1"]) == ("v0.66.1.2", "v1.0.0.1")
    assert pick("2026.11.0", ["2026.11.1", "2026.12.0", "2027.1.0"]) == ("2026.12.0", "2027.1.0")
    for series in ("17", "8.4", "8", "noble", "8.4-alpine"):  # series tags: digest refresh only
        assert pick(series, ["18", "9.0", "8.5", "9"]) == (None, None), series
    assert parse_tag("noble") is None and parse_tag("17") == ("", (17,), "")
    print("selftest ok")


if __name__ == "__main__":
    {"plan": lambda: print(json.dumps(plan(), indent=1)), "run": run, "check": check,
     "selftest": selftest}.get(sys.argv[1] if len(sys.argv) > 1 else "", lambda: sys.exit(__doc__))()
