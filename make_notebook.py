"""Generates masterclass_colab_downloader.ipynb. Run: python3 make_notebook.py"""
import json, pathlib

UPSTREAM_COMMIT = "5b2ebdb"  # feat: add --audio-only download mode (#20)
NOTEBOOK = "masterclass_colab_downloader.ipynb"

cells = []

def md(src):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": src})

def code(src, form=False):
    meta = {"cellView": "form"} if form else {}
    cells.append({"cell_type": "code", "metadata": meta, "execution_count": None, "outputs": [], "source": src})

md(r"""# MasterClass downloader for Google Colab

Downloads MasterClass **categories**, **classes** or **individual chapters** straight into a folder on your Google Drive — as **audio only** (default, ~1 MB/min) or **full video** (checkbox).

Built on [RythenGlyth/masterclass-dl](https://github.com/RythenGlyth/masterclass-dl) (compiled from source at a pinned commit; audio-only mode is upstream since [#20](https://github.com/RythenGlyth/masterclass-dl/pull/20)).

**Idempotent by design.** Output goes to Drive, the login session and the compiled binary are cached in `<download dir>/.masterclass/`, and every chapter is skipped if its final file already exists. If Colab disconnects, just *Run all* again.

---
## One-time setup: get your session into Drive

Colab has no interactive terminal or browser, so you log in **once on your own machine** and copy the session to Drive.

1. **Get the CLI**: download a build from the [releases page](https://github.com/RythenGlyth/masterclass-dl/releases), or `git clone` the repo and `go build -o masterclass-dl .` (needs Go 1.23+).
2. **Log in**:
   * email + password: `./masterclass-dl login you@example.com` (prompts for the password and a profile)
   * SSO on macOS (Google / Apple / company): sign in to masterclass.com in Safari, then `./masterclass-dl safari-login`
3. **Copy** `~/.masterclass/cookies.json` and `~/.masterclass/profile.json` into `My Drive/<download dir>/.masterclass/` (`Cmd+Shift+.` shows hidden folders in Finder).

**No CLI handy?** Export a Netscape-format `cookies.txt` for `masterclass.com` from Chrome/Firefox (e.g. the "Get cookies.txt LOCALLY" extension) and save it as `My Drive/<download dir>/.masterclass/cookies.txt` — or upload it when the login cell asks. The notebook converts it and picks your profile (`PROFILE` in cell 1 if you have several).

Sessions expire eventually; the login cell tells you when to refresh.
""")

code(r'''#@title 1 · Configuration { display-mode: "form" }
#@markdown **Where to save** (folder inside your Google Drive, relative to *My Drive*)
DRIVE_SUBDIR = "Masterclass"  #@param {type:"string"}

#@markdown **What to download** — edit the three lists in the code on the left (click *Show code*). Any list may be empty.
#@markdown * `CATEGORIES` — every class on a category page: `https://www.masterclass.com/homepage/<slug>`
#@markdown * `CLASSES` — whole classes: `https://www.masterclass.com/classes/<slug>` (or `/sessions/classes/<slug>`)
#@markdown * `CHAPTERS` — single lessons: `https://www.masterclass.com/classes/<slug>/chapters/<chapter-slug>`
CATEGORIES = [
    # "https://www.masterclass.com/homepage/business",
]
CLASSES = [
    # "https://www.masterclass.com/classes/gordon-ramsay-teaches-cooking",
]
CHAPTERS = [
    # "https://www.masterclass.com/classes/gordon-ramsay-teaches-cooking/chapters/introduction",
]

#@markdown **Video or audio?** Tick for full video (MP4, best quality, subtitles embedded). Untick for audio only.
DOWNLOAD_VIDEO = False  #@param {type:"boolean"}
#@markdown Audio format (audio mode only). `m4a` = original AAC track remuxed without re-encoding; `mp3` / `opus` re-encode at the bitrate below.
AUDIO_FORMAT = "m4a"  #@param ["m4a", "mp3", "opus"]
#@markdown Bitrate when re-encoding (ignored for `m4a`). `64K` is plenty for speech.
AUDIO_BITRATE = "64K"  #@param ["48K", "64K", "96K", "128K", "192K"]

#@markdown **Extras**
DOWNLOAD_PDFS = True  #@param {type:"boolean"}
DOWNLOAD_POSTERS = False  #@param {type:"boolean"}
#@markdown Max classes per category (0 = all)
LIMIT = 0  #@param {type:"integer"}
#@markdown Profile to use if your account has several (name, or 0-based index; blank = first). Only used with Option B (cookies.txt).
PROFILE = ""  #@param {type:"string"}
#@markdown Parallel HLS fragment downloads per file
CONCURRENCY = 4  #@param {type:"integer"}
#@markdown Full passes over the target list (later passes only retry what failed)
MAX_PASSES = 3  #@param {type:"integer"}

clean = lambda xs: [u.strip() for u in xs if u.strip()]
CATEGORIES, CLASSES, CHAPTERS = clean(CATEGORIES), clean(CLASSES), clean(CHAPTERS)
for u in CATEGORIES:
    assert "/homepage/" in u, f"Not a category URL: {u}"
for u in CLASSES:
    assert "/homepage/" not in u and "/chapters/" not in u, f"Not a class URL (put it in CATEGORIES or CHAPTERS): {u}"
for u in CHAPTERS:
    assert "/chapters/" in u, f"Not a chapter URL: {u}"
TARGETS = CATEGORIES + CLASSES + CHAPTERS
assert TARGETS, "Add at least one URL to CATEGORIES, CLASSES or CHAPTERS"
print(f"{len(CATEGORIES)} categories · {len(CLASSES)} classes · {len(CHAPTERS)} chapters")
for u in TARGETS: print("  ", u)
print("Mode:", "VIDEO (mp4 + subtitles)" if DOWNLOAD_VIDEO else
      f"AUDIO {AUDIO_FORMAT}" + ("" if AUDIO_FORMAT == "m4a" else f" @ {AUDIO_BITRATE}"))
''', form=True)

code(r"""#@title 2 · Mount Google Drive and prepare folders
from google.colab import drive
drive.mount('/content/drive', force_remount=False)

import pathlib
DOWNLOAD_DIR = pathlib.Path('/content/drive/MyDrive') / DRIVE_SUBDIR
STATE_DIR = DOWNLOAD_DIR / '.masterclass'       # cookies.json, profile.json, cached binary
BIN_DIR = STATE_DIR / 'bin'
for d in (DOWNLOAD_DIR, STATE_DIR, BIN_DIR):
    d.mkdir(parents=True, exist_ok=True)
print("Downloads →", DOWNLOAD_DIR)
print("State     →", STATE_DIR)
""")

code(r"""#@title 3 · Install yt-dlp and ffmpeg
import os, shutil, subprocess, sys
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "yt-dlp", "requests"], check=True)
if not shutil.which("ffmpeg"):
    subprocess.run(["apt-get", "-qq", "install", "-y", "ffmpeg"], check=True)
print("yt-dlp:", subprocess.run(["yt-dlp", "--version"], capture_output=True, text=True).stdout.strip())
print("ffmpeg:", subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True).stdout.splitlines()[0])

GO_VERSION = "1.23.4"
def ensure_go():
    go = "/usr/local/go/bin/go"
    if os.path.exists(go):
        out = subprocess.run([go, "version"], capture_output=True, text=True).stdout
        if "go1.23" in out or "go1.24" in out:
            print(out.strip()); return
        subprocess.run(["rm", "-rf", "/usr/local/go"], check=True)
    print(f"Installing Go {GO_VERSION} …")
    subprocess.run(f"curl -sSL https://go.dev/dl/go{GO_VERSION}.linux-amd64.tar.gz | tar -C /usr/local -xz", shell=True, check=True)
    print(subprocess.run([go, "version"], capture_output=True, text=True).stdout.strip())
""")

code(r"""#@title 4 · Build masterclass-dl from upstream (skipped when the cached binary matches)
import os, pathlib, subprocess

UPSTREAM_REPO = "https://github.com/RythenGlyth/masterclass-dl"
UPSTREAM_REF = "%s"   # pinned commit; set to "main" to track upstream

MCDL = BIN_DIR / "masterclass-dl"
MCDL_LOCAL = pathlib.Path("/content/masterclass-dl")
stamp = BIN_DIR / "build.ref"

def resolve_ref():
    out = subprocess.run(["git", "ls-remote", UPSTREAM_REPO, UPSTREAM_REF], capture_output=True, text=True).stdout
    return out.split()[0] if out.strip() else UPSTREAM_REF  # a branch/tag resolves; a sha is used as-is

want = resolve_ref()
if MCDL.exists() and stamp.exists() and stamp.read_text().strip() == want:
    print("Cached binary is up to date:", MCDL, "(", want[:12], ")")
else:
    ensure_go()
    src = pathlib.Path("/content/masterclass-dl-src")
    subprocess.run(["rm", "-rf", str(src)], check=True)
    subprocess.run(["git", "clone", "-q", UPSTREAM_REPO, str(src)], check=True)
    subprocess.run(["git", "-C", str(src), "checkout", "-q", want], check=True)
    print("Building", want[:12], "(first time takes ~1–2 min) …")
    env = dict(os.environ, PATH="/usr/local/go/bin:" + os.environ["PATH"], CGO_ENABLED="0")
    subprocess.run(["go", "build", "-o", str(MCDL_LOCAL), "."], cwd=src, env=env, check=True)
    tmp = MCDL.with_suffix(".tmp")           # temp + rename so an interrupted copy never leaves a half-written binary
    subprocess.run(["cp", str(MCDL_LOCAL), str(tmp)], check=True)
    os.replace(tmp, MCDL)
    stamp.write_text(want)
    print("Built and cached:", MCDL)

if not MCDL_LOCAL.exists():                  # Drive-mounted binaries sometimes can't be exec'd directly
    subprocess.run(["cp", str(MCDL), str(MCDL_LOCAL)], check=True)
os.chmod(MCDL_LOCAL, 0o755)
help_text = subprocess.run([str(MCDL_LOCAL), "download", "--help"], capture_output=True, text=True).stdout
assert "--audio-only" in help_text, "This build has no --audio-only flag — UPSTREAM_REF is too old"
print("OK — --audio-only supported")
""" % UPSTREAM_COMMIT)

code(r'''#@title 5 · Log in (reuses the cached session when still valid)
import os, json, subprocess, shutil
from datetime import datetime, timezone
from google.colab import files
import requests

ENV = dict(os.environ)

def mc(*args, **kw):
    return subprocess.run([str(MCDL_LOCAL), "--datDir", str(STATE_DIR), *args],
                          capture_output=True, text=True, env=ENV, **kw)

def session_ok(verbose=True):
    r = mc("status")
    ok = "Email:" in r.stdout and (STATE_DIR / "profile.json").exists()
    if verbose: print((r.stdout.strip() or r.stderr.strip()))
    return ok

# ---- Option B helper: Netscape cookies.txt -> the Go tool's cookies.json + profile.json ----
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36"
GO_END_OF_TIME = "9999-12-31T23:59:59Z"

def parse_netscape(path):
    out = []
    for line in open(path, encoding="utf-8", errors="replace"):
        http_only = line.startswith("#HttpOnly_")
        if http_only: line = line[len("#HttpOnly_"):]
        line = line.rstrip("\n")
        if not line.strip() or line.startswith("#"): continue
        f = line.split("\t")
        if len(f) < 7: continue
        domain, _, cpath, secure, exp, name = f[:6]; value = "\t".join(f[6:]).strip()
        host_only = not domain.startswith(".")
        domain = domain.lstrip(".")
        if not domain.endswith("masterclass.com"): continue
        out.append(dict(name=name, value=value, domain=domain, path=cpath or "/", secure=secure.upper() == "TRUE",
                        http_only=http_only, expires=int(exp) if exp.strip().lstrip("-").isdigit() else 0, host_only=host_only))
    return out

def write_cookie_jar(cookies, path):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    jar = {}
    for i, c in enumerate(cookies):
        key = ".".join(c["domain"].split(".")[-2:])             # jar key = eTLD+1 (tool uses no public-suffix list)
        persistent = c["expires"] > 0
        expires = datetime.fromtimestamp(c["expires"], timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if persistent else GO_END_OF_TIME
        jar.setdefault(key, {})[f'{c["domain"]};{c["path"]};{c["name"]}'] = {
            "Name": c["name"], "Value": c["value"], "Domain": c["domain"], "Path": c["path"], "SameSite": "",
            "Secure": c["secure"], "HttpOnly": c["http_only"], "Persistent": persistent, "HostOnly": c["host_only"],
            "Expires": expires, "Creation": now, "LastAccess": now, "SeqNum": i}
    path.write_text(json.dumps(jar))

def pick_profile(profiles):
    want = PROFILE.strip()
    if want:
        for p in profiles:
            if p.get("display_name", "").strip().lower() == want.lower(): return p
        if want.isdigit() and int(want) < len(profiles): return profiles[int(want)]
        raise SystemExit(f"PROFILE={want!r} not found; available: " + ", ".join(p.get("display_name", "?") for p in profiles))
    return profiles[0]

def login_from_cookies_txt(txt):
    cookies = parse_netscape(txt)
    if not any(c["name"] == "_mc_session" for c in cookies):
        raise SystemExit("❌ No _mc_session cookie in cookies.txt — export while fully logged in to masterclass.com.")
    r = requests.get("https://www.masterclass.com/jsonapi/v1/profiles?deep=true",
                     cookies={c["name"]: c["value"] for c in cookies},
                     headers={"User-Agent": UA, "Referer": "https://www.masterclass.com/", "Accept": "application/json"}, timeout=30)
    if r.status_code != 200:
        raise SystemExit(f"❌ profiles API returned {r.status_code}: cookies are probably stale. Re-export and retry.\n{r.text[:300]}")
    profiles = r.json()
    if not profiles: raise SystemExit("❌ No profiles on this account.")
    prof = pick_profile(profiles)
    write_cookie_jar(cookies, STATE_DIR / "cookies.json")
    (STATE_DIR / "profile.json").write_text(json.dumps(prof))
    print(f"Imported {len(cookies)} cookies; profile: {prof.get('display_name')}")

# ---------------------------------------------------------------------------------------------
if session_ok():
    print("\n✅ Existing session is valid.")
else:
    if (STATE_DIR / "cookies.json").exists():
        print("\n⚠ A cached session exists but is no longer valid — refreshing.\n")
    cookies_txt = STATE_DIR / "cookies.txt"
    if not cookies_txt.exists() and (DOWNLOAD_DIR / "cookies.txt").exists():
        shutil.move(DOWNLOAD_DIR / "cookies.txt", cookies_txt)

    if not cookies_txt.exists():
        print("No valid session. Either copy ~/.masterclass/cookies.json + profile.json from your Mac into", STATE_DIR)
        print("(then re-run this cell), or upload a Netscape-format cookies.txt now:")
        for name, data in files.upload().items():
            cookies_txt.write_bytes(data); break
    if not cookies_txt.exists():
        raise SystemExit("❌ No credentials provided.")
    login_from_cookies_txt(cookies_txt)

    if not session_ok():
        raise SystemExit("❌ Login failed — refresh your cookies and re-run this cell.")
    print("\n✅ Logged in. Session cached in", STATE_DIR)
''')

code(r"""#@title 6 · Download everything in CATEGORIES, CLASSES and CHAPTERS (safe to re-run / resume)
import subprocess, time, re

base_args = [str(MCDL_LOCAL), "--datDir", str(STATE_DIR), "download",
             "-o", str(DOWNLOAD_DIR),
             "--limit", str(LIMIT),
             "--concurrency", str(CONCURRENCY),
             f"--pdfs={'true' if DOWNLOAD_PDFS else 'false'}",
             f"--posters={'true' if DOWNLOAD_POSTERS else 'false'}"]
if not DOWNLOAD_VIDEO:
    base_args += ["--audio-only", "--audio-format", AUDIO_FORMAT]
    if AUDIO_FORMAT != "m4a":
        base_args += ["--audio-quality", AUDIO_BITRATE]
print("Mode:", "VIDEO" if DOWNLOAD_VIDEO else f"AUDIO ({AUDIO_FORMAT})")

FAIL_PATTERNS = re.compile(r"(yt-dlp failed|ERROR:|failed to |Warning: failed)", re.I)

def kind_of(url):
    return "category" if "/homepage/" in url else "chapter" if "/chapters/" in url else "class"

def run_target(url):
    print(f"\n{'='*80}\n▶ [{kind_of(url)}] {url}\n{'='*80}")
    p = subprocess.Popen(base_args + [url], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, env=ENV, bufsize=1)
    failures = 0
    for line in p.stdout:
        if line.startswith("[download]") and "%" in line and "ETA" in line:   # collapse progress spam
            print("\r" + line.rstrip()[:110], end="", flush=True); continue
        if FAIL_PATTERNS.search(line):
            failures += 1
        print(line, end="")
    p.wait()
    return failures + (1 if p.returncode != 0 else 0)

pending = list(TARGETS)
for n in range(1, MAX_PASSES + 1):
    print(f"\n\n######## PASS {n}/{MAX_PASSES} — {len(pending)} target(s) ########")
    still = []
    for url in pending:
        if (f := run_target(url)):
            print(f"\n⚠ {f} problem(s) in {url}; will retry on next pass")
            still.append(url)
    pending = still
    if not pending:
        print("\n✅ All targets completed with no reported errors."); break
    time.sleep(10)
else:
    print("\n⚠ Some targets still reported errors after", MAX_PASSES, "passes:", *pending, sep="\n  ")
    print("Re-running this cell is safe: finished files are skipped.")
""")

code(r"""#@title 7 · Summary of what's on Drive
EXTS = ("mp4", "m4a", "mp3", "opus")
classes = sorted(p for p in DOWNLOAD_DIR.iterdir() if p.is_dir() and not p.name.startswith("."))
grand = {e: 0 for e in EXTS}; total_bytes = 0
for c in classes:
    counts = {e: sorted(c.glob(f"*.{e}")) for e in EXTS}
    parts = list(c.glob("*.part*")) + list(c.glob("*.ytdl"))
    size = sum(f.stat().st_size for e in EXTS for f in counts[e])
    total_bytes += size
    for e in EXTS: grand[e] += len(counts[e])
    summary = "  ".join(f"{len(v):3d} {e}" for e, v in counts.items() if v) or "   (no media yet)"
    flag = "  ⏳ unfinished parts" if parts else ""
    print(f"{summary:<36} {size/1e6:8.1f} MB  {c.name}{flag}")
print(f"\n{len(classes)} classes · " + " · ".join(f"{n} {e}" for e, n in grand.items() if n) + f" · {total_bytes/1e9:.2f} GB")
""")

md(r"""## Notes

* **Resuming.** A chapter is only written under its final name (`001-Title.m4a` / `.mp4`) after yt-dlp finishes post-processing; an interrupted download leaves `*.part` files that are resumed next time. PDFs and poster images are small and are re-fetched on every run (upstream has no skip for them yet).
* **Mixing audio and video.** Audio and video files sit side by side in the same class folder, each with its own skip check. Typical flow: run everything in audio mode, then put the few classes that need visuals into `CLASSES`/`CHAPTERS`, tick `DOWNLOAD_VIDEO`, and run cell 6 again.
* **Changing the audio format later** downloads everything again into new files (the skip check is per filename). To shrink files you already have, re-encode locally instead: `ffmpeg -i in.m4a -c:a libopus -b:a 48k out.opus`.
* **Sizes.** Audio ≈ 1 MB/min (`m4a`) or ≈ 0.5 MB/min at `64K`; 1080p video ≈ 1–2 GB per class.
* **Tracking upstream.** Cell 4 pins a commit for reproducibility. Set `UPSTREAM_REF = "main"` to always build the latest; the cache key is the resolved commit, so it rebuilds only when upstream changes.
""")

nb = {
    "cells": cells,
    "metadata": {
        "colab": {"name": NOTEBOOK, "provenance": []},
        "kernelspec": {"display_name": "Python 3", "name": "python3"},
        "language_info": {"name": "python"},
    },
    "nbformat": 4, "nbformat_minor": 0,
}
out = pathlib.Path(__file__).parent / NOTEBOOK
out.write_text(json.dumps(nb, indent=1))
print("wrote", out, out.stat().st_size, "bytes")
