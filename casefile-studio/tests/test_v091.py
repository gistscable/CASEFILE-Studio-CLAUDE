"""v0.4.91 When YouTube says "Sign in to confirm you're not a bot".

YouTube sometimes refuses every download from an internet connection for hours
(usually after many downloads in a row). The fetch now stops at the first refusal
(retrying makes the block longer), says so in plain words once, and lets you add
your YouTube sign-in (a cookies.txt from your browser) that yt-dlp sends with
every request. No network: a stand-in yt-dlp refuses unless it gets --cookies.
"""
import json
import re
import stat
import subprocess
import sys
from pathlib import Path

import pytest

import app as server
import fetcher
from test_fetcher import FAKE, calls, project_with_guide, wait

APP = Path(__file__).resolve().parent.parent

# The stand-in yt-dlp, but YouTube's bot check answers unless --cookies is given (and it notes the cookie file it got)
BOT = FAKE.replace(
    'if vid in os.environ.get("FAKE_YTDLP_FAIL", ""):',
    'if os.environ.get("FAKE_YTDLP_BOT") and "--cookies" not in args:\n'
    '    print("ERROR: [youtube] " + vid + ": Sign in to confirm you\\u2019re not a bot. Use --cookies-from-browser or --cookies for the authentication.", file=sys.stderr); sys.exit(1)\n'
    'if "--cookies" in args:\n'
    '    with open(log + ".cookies", "a") as f:\n'
    '        f.write(open(args[args.index("--cookies") + 1]).read().splitlines()[-1] + chr(10))\n'
    'if vid in os.environ.get("FAKE_YTDLP_FAIL", ""):',
)
assert BOT != FAKE

COOKIES = "# Netscape HTTP Cookie File\n" + "\n".join(
    "\t".join([".youtube.com", "TRUE", "/", "TRUE", "1999999999", name, "value" + name]) for name in ("SID", "HSID", "LOGIN_INFO")
) + "\n"


@pytest.fixture
def bot_ytdlp(tmp_path, monkeypatch):
    script = tmp_path / "yt-dlp"
    script.write_text(BOT.format(python=sys.executable), encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    log = tmp_path / "calls.jsonl"
    monkeypatch.setenv("CASEFILE_YTDLP", str(script))
    monkeypatch.setenv("FAKE_YTDLP_LOG", str(log))
    monkeypatch.setenv("FAKE_YTDLP_BOT", "1")
    monkeypatch.delenv("CASEFILE_YTDLP_COOKIES", raising=False)
    return log


def test_the_bot_check_is_recognised():
    assert fetcher.bot_check("ERROR: [youtube] ngsEqcT0GUo: Sign in to confirm you’re not a bot. Use --cookies-from-browser")
    assert fetcher.bot_check("Sign in to confirm you're not a bot") and fetcher.bot_check("HTTP Error 429: Too Many Requests")
    assert not fetcher.bot_check("ERROR: [youtube] x: Video unavailable") and not fetcher.bot_check(None)


def test_a_cookies_file_is_checked_before_it_is_saved():
    assert fetcher.cookies_check(COOKIES)[0]
    assert fetcher.cookies_check("#HttpOnly_.youtube.com\tTRUE\t/\tTRUE\t1\tSID\tv\n")[0]
    ok, msg, _ = fetcher.cookies_check("hello, this is not a cookie file")
    assert not ok and "cookies.txt" in msg
    ok, msg, _ = fetcher.cookies_check(".example.com\tTRUE\t/\tTRUE\t1\tSID\tv\n")
    assert not ok and "no YouTube cookies" in msg


def test_a_blocked_fetch_stops_at_once_and_says_why(isolated, bot_ytdlp):
    c, _ = isolated
    url = project_with_guide(c)
    job = wait(c.post(url + "/fetch", json={"backend": "yt-dlp", "confirm_responsibility": True}).json()["job_id"])
    assert job["status"] == "done"
    res = job["result"]["results"]
    assert job["result"]["fetched"] == 0 and len(res) == 5
    assert len(calls(bot_ytdlp)) == 1  # one ask, no retries, no more videos: the block doesn't get longer
    first, rest = res[0], res[1:]
    assert first["error"] == fetcher.BOT_MESSAGE and first["blocked"]
    assert "not a problem with the guide" in first["error"] and "cookies.txt" in first["error"]
    assert all(r["error"] in (fetcher.BOT_MESSAGE, fetcher.NOT_TRIED) and r["blocked"] for r in rest)
    assert any(r["error"] == fetcher.NOT_TRIED for r in rest)
    files = job["files"]
    assert all(f["status"] == "failed" for f in files.values())


def test_with_your_youtube_sign_in_the_same_fetch_works(isolated, bot_ytdlp):
    c, _ = isolated
    url = project_with_guide(c)
    assert c.get("/api/fetch/cookies").json()["saved"] is False
    assert c.post("/api/fetch/cookies", json={"text": "not cookies"}).status_code == 422
    r = c.post("/api/fetch/cookies", json={"text": COOKIES})
    assert r.status_code == 200 and r.json()["saved"] and "3 cookies" in r.json()["message"]
    f = server.youtube_cookies_path()
    assert f.read_text() == COOKIES and stat.S_IMODE(f.stat().st_mode) == 0o600
    yt = c.get(url + "/fetch").json()["backends"]["yt-dlp"]
    assert yt["signed_in"] and "using your YouTube sign-in" in yt["detail"]

    job = wait(c.post(url + "/fetch", json={"backend": "yt-dlp", "confirm_responsibility": True}).json()["job_id"])
    assert job["result"]["fetched"] == 5 and job["result"]["failed"] == 0, job["result"]
    log = calls(bot_ytdlp)
    assert log and all("--cookies" in a for a in log)
    # each download got its own copy of your file (yt-dlp writes back into it), removed afterwards
    assert all(a[a.index("--cookies") + 1] != str(f) for a in log)
    got = Path(str(bot_ytdlp) + ".cookies").read_text().splitlines()
    assert len(got) == len(log) and set(got) == {COOKIES.splitlines()[-1]}  # yt-dlp read your cookies each time
    assert not list((server.DATA / "fetch-work").rglob("cookies.txt"))
    assert f.read_text() == COOKIES

    assert c.delete("/api/fetch/cookies").json()["saved"] is False and not f.exists()


def test_cookies_from_the_environment_work_too(tmp_path, monkeypatch):
    jar = tmp_path / "c.txt"
    jar.write_text(COOKIES)
    monkeypatch.setenv("CASEFILE_YTDLP_COOKIES", str(jar))
    assert fetcher.YtDlp(binary="yt-dlp", cookies=tmp_path / "none.txt").cookies == jar
    saved = tmp_path / "saved.txt"
    saved.write_text(COOKIES)
    assert fetcher.YtDlp(binary="yt-dlp", cookies=saved).cookies == saved  # the one you added wins
    monkeypatch.delenv("CASEFILE_YTDLP_COOKIES")
    assert fetcher.YtDlp(binary="yt-dlp", cookies=tmp_path / "none.txt").cookies is None


def test_your_sign_in_is_never_committed_or_put_in_the_image():
    root = APP.parent
    r = subprocess.run(["git", "check-ignore", "-q", "casefile-studio/data/private/youtube-cookies.txt"], cwd=root)
    assert r.returncode == 0
    assert "data/private/" in (APP / ".dockerignore").read_text().split()


def test_the_built_app_explains_the_block_and_has_the_sign_in():
    js = (APP / "web" / "assets" / "app.js").read_text()
    for s in ("YouTube is blocking downloads from your internet connection", "/api/fetch/cookies", "Get cookies.txt LOCALLY",
              "Blocked by YouTube (bot check)", "Not tried: YouTube is blocking"):
        assert s in js, s
    assert fetcher.NOT_TRIED.startswith("Not tried: YouTube is blocking") and fetcher.BOT_MESSAGE.startswith("YouTube blocked this download")


def test_version_is_0_4_91():
    v = json.loads((APP / "package.json").read_text())["version"]
    assert v == "0.4.91" and server.app.version == v
    html = (APP / "web" / "index.html").read_text()
    assert f"app.css?v={v}" in html and f"app.js?v={v}" in html
    assert re.search(rf"\(v{re.escape(v)}\)", (APP / "prompts" / "3_Editor_Add-on_for_Casefile_Studio.md").read_text())
