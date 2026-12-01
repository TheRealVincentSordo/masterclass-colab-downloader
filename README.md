# masterclass-colab-downloader

A Google Colab notebook that downloads MasterClass **categories**, **classes** or **individual chapters** straight into your Google Drive — as **audio only** (default) or **full video** — and can be stopped and restarted at any time without redoing finished work.

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/TheRealVincentSordo/masterclass-colab-downloader/blob/main/masterclass_colab_downloader.ipynb)

Built on [RythenGlyth/masterclass-dl](https://github.com/RythenGlyth/masterclass-dl), compiled from source inside the notebook at a pinned commit. Audio-only mode (`--audio-only`, `--audio-format`, `--audio-quality`) is upstream since [#20](https://github.com/RythenGlyth/masterclass-dl/pull/20).

You need an active MasterClass subscription. Downloads are for your own personal, offline use.

## Why this exists

I'm writing this from inside an active war zone. The government is scrambling GPS and throttling the internet, so a 1080p MasterClass video that would take minutes at home takes most of an evening here — if the connection holds at all.

Twenty years ago I had an ad-hoc interview with TiVo at a career fair. The question was: how do you get a lot of data from one place to another over a link that can't take it all at once? The answer that got me a second conversation was *don't move it all at once* — break it into small pieces and send just those, as they're ready. Streaming, before everybody called it that.

Same idea today. Instead of dragging whole classes across a bad link to my laptop, this notebook has Google's servers do the fetching and encoding on their side, drops the result into Google Drive in small chapter-sized files, and Drive streams those down to me piece by piece whenever the network lets it. All I do is run a notebook. Audio only, because at ~1 MB per minute even a hostile connection gets there eventually, and most of what I want from these classes is what the instructor is saying.

None of this would exist without [RythenGlyth](https://github.com/RythenGlyth) and the hard work behind `masterclass-dl`, which does all the actual talking to MasterClass. This repo is just a thin layer that puts it in Colab and adds a few knobs; the audio-only mode was contributed back upstream.

## What it does

| | |
|---|---|
| **Inputs** | three lists in cell 1: `CATEGORIES` (`/homepage/<slug>`), `CLASSES` (`/classes/<slug>`), `CHAPTERS` (`/classes/<slug>/chapters/<slug>`) |
| **Audio** | `m4a` = original AAC track, remuxed, no re-encode (~1 MB/min); or `mp3` / `opus` at 48–192 kbit/s |
| **Video** | tick `DOWNLOAD_VIDEO` → MP4, best quality, subtitles embedded (upstream behaviour) |
| **Extras** | class-guide PDFs (on by default), poster/fanart images (off) |
| **Output** | `My Drive/<folder>/<Class Title>/001-Chapter.m4a`, Plex/Jellyfin-friendly naming |
| **Resumable** | finished files are skipped; interrupted ones resume from their `.part`; up to `MAX_PASSES` retry passes over anything that errored |
| **Cached** | compiled binary and login session live in `<folder>/.masterclass/` on Drive, so later runs skip the build and the login |

## Logging in

Colab has no interactive terminal and no browser, so the login happens **once on your own machine** with the `masterclass-dl` CLI, and the resulting session files are copied to Drive. Every later Colab run reuses them until they expire.

### 1. Get the `masterclass-dl` binary on your machine

Either download a prebuilt executable from the [releases page](https://github.com/RythenGlyth/masterclass-dl/releases), or build it from source (needs [Go](https://go.dev/dl/) 1.23+):

```bash
git clone https://github.com/RythenGlyth/masterclass-dl.git
cd masterclass-dl
go build -o masterclass-dl .
```

### 2. Log in

**Email + password accounts**

```bash
./masterclass-dl login you@example.com
```

You're prompted for the password (nothing is stored except the resulting session cookies), then asked to pick a profile if the account has more than one.

**SSO accounts (Google / Apple / company login) — macOS**

Sign in to masterclass.com in Safari, then:

```bash
./masterclass-dl safari-login
```

It reads the session straight out of Safari — no password needed. If it can't read the cookie database, give Terminal *Full Disk Access* in System Settings → Privacy & Security.

Either command writes two files:

```
~/.masterclass/cookies.json
~/.masterclass/profile.json
```

Check with `./masterclass-dl status` — it should print your email and subscription.

### 3. Copy the session to Drive

Put both files in `My Drive/<your download folder>/.masterclass/` (create the folder; `Cmd+Shift+.` shows hidden folders in Finder). The notebook's login cell finds them there and verifies them.

### Alternative: `cookies.txt` export (any OS, SSO-friendly)

If you'd rather not build or run the CLI locally: log in to masterclass.com in Chrome or Firefox, export the cookies for `masterclass.com` in *Netscape* format with an extension such as "Get cookies.txt LOCALLY" (Chrome) or "cookies.txt" (Firefox), and either save it as `My Drive/<folder>/.masterclass/cookies.txt` or upload it when the login cell asks. The notebook converts it into the tool's cookie store and selects your profile (set `PROFILE` in cell 1 if you have several) in pure Python — no fork or patch of upstream needed.

Sessions expire after a while; when they do, the login cell says so — just repeat step 2 and 3 (or re-export `cookies.txt`).

## Usage

1. Open the notebook in Colab (badge above), **File → Save a copy in Drive**.
2. Fill in cell 1: Drive folder, URLs, audio/video.
3. **Runtime → Run all**. The first run compiles the tool (~1–2 min); later runs skip that.
4. If Colab disconnects, Run all again — nothing finished is redone.

Typical flow: everything in audio mode first, then the few classes that need visuals in `CLASSES` with `DOWNLOAD_VIDEO` ticked. Audio and video files sit side by side in the same class folder.

## Repository layout

```
masterclass_colab_downloader.ipynb   the notebook (generated — don't hand-edit)
make_notebook.py                     generator; edit this, then `python3 make_notebook.py`
```

The notebook is generated from `make_notebook.py` so diffs stay readable in pull requests.

## License

MIT — see [LICENSE](LICENSE). This project is not affiliated with MasterClass.
