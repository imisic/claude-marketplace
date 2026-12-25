"""Every value here is invented. Tokens are put together at run time so that this file doesn't trip secret scanners itself."""
import json
import os
import subprocess
import sys
import tarfile
import time
import zipfile

import pytest

SCRIPTS = os.path.join(os.path.dirname(__file__), "..", "scripts")
SCAN, GATE = os.path.join(SCRIPTS, "leak_scan.py"), os.path.join(SCRIPTS, "publish_gate.sh")
A = "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8S9t0U1v2W3x4Y5z6"
PW = "S3cr3t" + "Pw9xx"
KEY = "AK" + "IA" + "ABCDEFGHIJKLMNOP"
HEX = "9f8e7d" + "6c5b4a"

LEAKS = {
    "provider-token": ["s" + "k-proj-" + A[:40], "s" + "k-ant-api03-" + A[:40], "s" + "k-or-v1-" + "a1b2c3d4" * 8, "gh" + "p_" + A[:36], "github" + "_pat_" + A[:50], "gl" + "pat-" + A[:20], "xo" + "xb-1234567890-" + A[:24],
                       "s" + "k_live_" + A[:24], "np" + "m_" + A[:36], "h" + "f_" + A[:34], "GOC" + "SPX-" + A[:28], "S" + "G." + A[:22] + "." + A[:43], "ts" + "key-auth-" + A[:30], "dc" + "kr_pat_" + A[:27], "do" + "p_v1_" + "a1b2c3d4" * 8, KEY],
    "private-key": ["-----BEGIN " + "PGP PRIVATE KEY BLOCK-----", "-----BEGIN " + "ENCRYPTED PRIVATE KEY-----", "-----BEGIN " + "OPENSSH PRIVATE KEY-----"],
    "webhook-url": ["https://hooks." + "slack.com/services/T00000000/B00000000/" + A[:24]],
    "url-password": [f"postgres://app:{PW}@db.example.com:5432/app", f"https://user:{PW}@git.example.com/x.git"],
    "auth-header": ["curl -u " + f"admin:{PW} https://x.example.com", "Authorization: Bearer " + A[:32]],
    "credential-assignment": [f'{{"password": "{PW}"}}', f"password: {PW}", f"MYSQL_PASSWORD={PW}", f"APP_SECRET={HEX}", f"WEATHER_API_KEY={HEX}3f2e", f"'password' => '{PW}',", f"dbPassword = '{PW}'", 'password = "antelope' + 'orchid"'],
    "private-host": ["http://nas" + ".lan:8080", "url = 'https://sample-quartz" + ".lan/status'", "box.tail1234" + ".ts.net"],
    "private-ip": ["ssh 100.101" + ".102.103", "host 192.168" + ".7.9", "fd7a" + ":115c:a1e0::1"],
    "home-path": ["C:\\Users" + "\\quinn\\Projects", "/Users" + "/quinn/x", "cd /home" + "/quinn", "projects/-home" + "-quinn-Projects-x"],
    "iban": ["GB82WEST" + "12345698765432"],
}
HARMLESS = [
    "- Pass: document file list", "API_KEY=your-key-here", "password: ${DB_PASSWORD}", "password: string;", '$password = $request->input("password");', 'secret = os.environ["APP_SECRET"]', "/home/user/project", "jane@example.com",
    "upgrade to 10.2.3", "203.0.113.7", "APP_SECRET=", "password: ********", "const access_token = getAccessToken();", "<label>Password: required field</label>", "http://127.0.0.1:3000", 'token = "HTTP/1.1"', "max_tokens: 4096",
    'publicKeyToken="31bf3856ad364e35"', "source = self.home / 'photo.png'", "'password' => 'required|min:12'", "'password' => 'auth.reset.title'", "token_env = 'GITHUB_TOKEN_2'",
]


@pytest.fixture
def scan(tmp_path):
    terms = tmp_path / "terms"
    terms.write_text("medium (?i)\\b(?:Quartz[\\s_\\-.]*Heron|Ana\\ Perleska|Perleska)\\b\n")

    def run(path, *args, private=str(terms)):
        r = subprocess.run([sys.executable, "-B", SCAN, str(path), "--json", *args], capture_output=True, text=True, env={**os.environ, "LEAK_SCAN_PRIVATE": private})
        return r.returncode, json.loads(r.stdout) if r.stdout.startswith("{") else r.stderr
    return run


@pytest.fixture
def ship(tmp_path):
    d = tmp_path / "ship"
    d.mkdir()
    return d


def rules(result):
    return {f["rule"] for f in result[1]["findings"]}


@pytest.mark.parametrize("rule,line", [(r, v) for r, vs in LEAKS.items() for v in vs])
def test_leak_is_found(scan, ship, rule, line):
    (ship / "a.txt").write_text(f"x\n{line}\n")
    code, out = scan(ship)
    assert code == 1 and rule in rules((code, out)), out
    assert {f["line"] for f in out["findings"]} == {2}


@pytest.mark.parametrize("line", HARMLESS)
def test_harmless_line_is_quiet(scan, ship, line):
    (ship / "a.txt").write_text(line + "\n")
    assert scan(ship)[0] == 0


def test_secret_is_never_printed_whole(scan, ship):
    (ship / "a.txt").write_text(f"password: {PW}\n{KEY}\n")
    assert PW not in json.dumps(scan(ship)[1]) and KEY not in json.dumps(scan(ship)[1])


@pytest.mark.parametrize("path", [".claude/notes.txt", "vendor/a.txt", "storage/a.txt", "yarn.lock", ".vscode/a.json"])
def test_no_folder_is_passed_over_quietly(scan, ship, path):
    (ship / path).parent.mkdir(parents=True, exist_ok=True)
    (ship / path).write_text(KEY)
    assert "provider-token" in rules(scan(ship))


def test_node_modules_is_named_and_can_be_read(scan, ship):
    (ship / "node_modules").mkdir()
    (ship / "node_modules/a.txt").write_text("QuartzHeron")
    code, out = scan(ship)
    assert code == 0 and out["skipped_dirs"] == {"node_modules": 1}
    assert "private-term" in rules(scan(ship, "--all-folders"))


@pytest.mark.parametrize("name,hit", [(".env", True), (".env.example", False), (".claude/settings.local.json", True), ("app.js.map", True), ("id_ed25519", True), ("prod-dump.sql", True), ("001_add_users.sql", False), ("README.md", False)])
def test_risky_file_names(scan, ship, name, hit):
    (ship / name).parent.mkdir(exist_ok=True)
    (ship / name).write_text("x")
    assert ("risky-file" in rules(scan(ship))) == hit


@pytest.mark.parametrize("line", ["class BenchQuartzHeronPanel:", "quartzheron_url", "Ana Perleska", "perleska"])
def test_private_names_also_inside_identifiers(scan, ship, line):
    (ship / "a.py").write_text(line)
    assert "private-term" in rules(scan(ship))


def test_names_in_paths_and_links(scan, ship):
    (ship / "QuartzHeron").mkdir()
    (ship / "lib").symlink_to("QuartzHeron")
    assert {f["file"].rsplit("/", 1)[-1] for f in scan(ship)[1]["findings"]} >= {"lib (link target)"}
    (ship / "QuartzHeron/a.txt").write_text("x")
    assert any("path" in f["note"] for f in scan(ship)[1]["findings"])


def test_inside_archives_binaries_and_utf16(scan, ship):
    with zipfile.ZipFile(ship / "doc.docx", "w") as z:
        z.writestr("docProps/core.xml", "<dc:creator>Ana Perleska</dc:creator>")
    (ship / "in.txt").write_text(KEY)
    with tarfile.open(ship / "b.tar.gz", "w:gz") as t:
        t.add(ship / "in.txt", "in.txt")
    (ship / "in.txt").unlink()
    (ship / "pic.png").write_bytes(b"\x89PNG\0\0" + b"Author Ana Perleska" + b"\0")
    (ship / "win.txt").write_bytes("Ana Perleska".encode("utf-16"))
    out = scan(ship)[1]
    assert {f["file"].split("/ship/")[1] for f in out["findings"]} == {"doc.docx!docProps/core.xml", "b.tar.gz!in.txt", "pic.png", "win.txt"}
    assert [p.rsplit("/", 1)[-1] for p in out["open_yourself"]] == ["pic.png"]


def test_allowed_lines_are_counted(scan, ship):
    (ship / "a.txt").write_text(f"{KEY} ship-allow\n")
    code, out = scan(ship)
    assert code == 0 and out["read"]["allowed_lines"] == 1


def test_no_private_list_is_not_a_pass(scan, ship):
    (ship / "a.txt").write_text("x")
    assert scan(ship, private="/nonexistent")[0] == 3
    assert scan(ship, "--allow-no-private", private="/nonexistent")[1]["trustworthy"] is False


def test_history_finds_what_the_files_no_longer_show(scan, ship):
    def git(*a):
        subprocess.run(["git", "-C", str(ship), "-c", "user.name=T", "-c", "user.email=t@example.com", *a], check=True, capture_output=True)
    git("init", "-q")
    (ship / "QuartzHeron.txt").write_text("ok\n")
    (ship / "big.txt").write_bytes(b"ok\n" + b"." * 2097152 + b"\nPerleska\n")
    git("add", "."), git("commit", "-qm", "one")
    git("mv", "QuartzHeron.txt", "public.txt"), git("rm", "-q", "big.txt"), git("commit", "-qm", f"remove {KEY}")
    assert scan(ship / "public.txt")[0] == 0
    found = {(f["rule"], f["file"].split(":")[-1].split(" ")[0]) for f in scan(ship, "--history", "HEAD")[1]["findings"]}
    assert found >= {("private-term", "QuartzHeron.txt"), ("private-term", "big.txt"), ("provider-token", "commit")}


def test_long_lines_stay_fast(scan, ship):
    (ship / "a.js").write_text("var a_b_c-d.e=" * 40000)
    start = time.time()
    scan(ship)
    assert time.time() - start < 8


def test_the_older_require_private_flag_still_works(scan, ship):
    (ship / "a.txt").write_text("x")
    assert scan(ship, "--require-private")[0] == 0
    assert scan(ship, "--require-private", "--allow-no-private", private="/nonexistent")[0] == 3


def test_gate_refuses_to_run_without_a_private_list(ship):
    def git(*a):
        subprocess.run(["git", "-C", str(ship), "-c", "user.name=T", "-c", "user.email=t@example.com", *a], check=True, capture_output=True)
    git("init", "-q")
    (ship / "a.txt").write_text("x")
    git("add", "."), git("commit", "-qm", "one")
    r = subprocess.run(["bash", GATE, "--repo", str(ship), "--ref", "HEAD", "--identity", "t@example.com"], capture_output=True, text=True, env={**os.environ, "LEAK_SCAN_PRIVATE": "/nonexistent"})
    assert r.returncode == 1 and "no private list" in r.stdout
