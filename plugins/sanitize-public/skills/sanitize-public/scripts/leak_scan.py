#!/usr/bin/env python3
"""
leak_scan.py - find private data in what is about to be published: a file, a folder, an archive, or a Git ref with its history.

    python3 leak_scan.py PATH                    scan a file, folder or archive
    python3 leak_scan.py PATH --severity high    only what never ships
    python3 leak_scan.py PATH --json             for hooks and CI
    python3 leak_scan.py PATH --all-folders      also node_modules, .git: for a finished download
    python3 leak_scan.py PATH --ocr              also read the text in pictures (needs tesseract)
    python3 leak_scan.py REPO --history REF      every version of every file, path and message reachable from REF

Exit codes: 0 clean at the severity floor (default medium), 1 findings, 2 bad invocation, 3 no private layer.

Two layers. The rules below are generic and safe to publish. Your own names, clients, products and hosts load from $LEAK_SCAN_PRIVATE, else ~/.config/leak-scan/private-terms, one `<low|medium|high> <regex>` per line, `#` for comments. You write that file and it stays on your machine. Without it most real leaks look clean, so the scan stops with exit 3 unless --allow-no-private is given.

What it can't see: plans, opinions, a client described but not named. references/patterns.md lists those for a reader. A line containing ship-allow is skipped and counted.

Standard library only.
"""

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import zipfile

SEV_RANK = {"low": 0, "medium": 1, "high": 2}

# Values that stand for a secret instead of being one.
PLACEHOLDER = re.compile(
    r"^(?:\W*|x+|\*+|\.+|.*(?:changeme|change[_-]me|example|placeholder|redacted|dummy|your[_-]|my[_-](?:secret|password|token|key)|replace|insert|goes[_-]?here|<|\$\{|\$\(|\{\{|%\(|xxxx|\*\*\*).*"
    r"|(?:null|none|nil|true|false|undefined|string|str|text|required|optional|hidden|hashed|secret|password|passwd|token|user|pass|pw|pwd|username|admin|root|test|foo|bar|env)\W*)$", re.IGNORECASE)
REFERENCE = re.compile(r"^(?:\$|%|@|&|process\.env|os\.|env\(|getenv|config\(|self\.|this\.|request\.|ENV\[)|[()\[\]{};]")
PLACEHOLDER_USER = {"user", "username", "you", "yourname", "your-name", "me", "name", "runner", "ubuntu", "node", "vscode", "app", "appuser", "www-data", "shared", "public", "default", "alice", "bob", "jane", "john", "example", "test", "dev", "docker", "linuxbrew", "coder"}
EXAMPLE_MAIL = re.compile(r"@(?:[\w.\-]*\.)?(?:example\.(?:com|org|net)|example|test|invalid|localhost|users\.noreply\.github\.com|anthropic\.com|openai\.com)$|^(?:git|noreply|no-reply)@", re.IGNORECASE)

# Starts at the keyword itself, not at the start of the name: MYSQL_PASSWORD, dbPassword and password all match, and a minified line stays fast.
SECRET_KEY = (r"(?:(?<![A-Za-z])|(?<=[a-z0-9])(?=[A-Z]))"
              r"(?i:pass(?:word|wd|phrase)|pwd|secret|token|api[_-]?key|access[_-]?key|secret[_-]?key|private[_-]?key|auth[_-]?key|encryption[_-]?key|app[_-]?key|credentials?|db[_-]?pass)")


def real_value(m):
    """A credential assignment counts when the value looks typed in, not looked up."""
    key, quoted, bare = m.group("key"), m.group("quoted"), m.group("bare")
    value = quoted if quoted is not None else bare
    if value is None or len(value) < 6 or m.string[:m.start()].endswith("publicKey") or PLACEHOLDER.match(value) or REFERENCE.search(value):
        return False
    if re.search(r"\s", value) or re.search(r"(?:required|nullable|confirmed|min:|max:)", value):
        return False
    if re.fullmatch(r"[\d._,]+", value) and not re.search(r"pass|pwd", key, re.IGNORECASE):
        return False                       # max_tokens: 4096
    if re.search(r"^(?:https?:/|\.{0,2}/|~/)", value) or re.fullmatch(r"[\w\-]+\.(?:php|js|ts|py|json|ya?ml|txt|pem|key|env)", value):
        return False                       # a path or file name
    if re.fullmatch(r"[A-Z][A-Z0-9_]+", value) and "_" in value:
        return False                       # the NAME of an environment variable
    if re.search(r"/\d+(?:\.\d+)?$", value) or re.fullmatch(r"[\w\-]+(?:[.:/][\w\-]+)+", value) and not re.search(r"\d.*[A-Za-z].*\d", value):
        return False                       # HTTP/1.1, auth.reset.title
    if re.search(r"\d", value):
        return True
    # Letters only: "antelopeorchid" as a password counts, 'csrf' or 'reset_link' as a token name doesn't.
    return quoted is not None and bool(re.search(r"pass|pwd|secret", key, re.IGNORECASE)) and len(value) >= 10 and not re.search(r"[_\-.]", value)


def real_url_password(m):
    pw = m.group("pw")
    return not (PLACEHOLDER.match(pw) or REFERENCE.search(pw))


def real_user(m):
    return m.group("user").lower() not in PLACEHOLDER_USER


def real_mail(m):
    return not EXAMPLE_MAIL.search(m.group(0))


def real_iban(m):
    s = m.group(0).replace(" ", "")
    return 15 <= len(s) <= 34 and int("".join(str(int(c, 36)) for c in s[4:] + s[:4])) % 97 == 1


# (id, severity, regex, note, optional check on the match)
# high: a credential, never ships. medium: identifies you, your machine or your network. low: look once.
RULES = [
    ("private-key", "high", r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----|\bAGE-SECRET-KEY-1[0-9A-Z]{20,}|\bPuTTY-User-Key-File-\d", "private key", None),
    ("provider-token", "high",
     r"\b(?:sk-(?:proj|svcacct|admin|ant|or|lf)-[\w\-]{20,}|sk-[A-Za-z0-9]{20,}|xai-[A-Za-z0-9]{40,}|pplx-[A-Za-z0-9]{40,}|gsk_[A-Za-z0-9]{40,}|r8_[A-Za-z0-9]{30,}|hf_[A-Za-z0-9]{30,}"
     r"|(?:AKIA|ASIA)[0-9A-Z]{16}|AIza[\w\-]{35}|AQ\.Ab8RN6[\w\-]{30,}|GOCSPX-[\w\-]{20,}|ya29\.[\w\-]{30,}"
     r"|gh[pour]_[A-Za-z0-9]{30,}|ghs_[\w.\-]{36,}|github_pat_\w{40,}|gl(?:pat|dt|rt|cbt|ptt|ft|soat|agent)-[\w\-]{20,}"
     r"|xox[abeoprs]-[A-Za-z0-9\-]{10,}|xapp-\d-[A-Za-z0-9\-]{20,}|[sr]k_(?:live|test)_[A-Za-z0-9]{16,}|whsec_[A-Za-z0-9+/=]{24,}"
     r"|npm_[A-Za-z0-9]{36}|pypi-AgE[\w\-]{40,}|dckr_[po]at_[\w\-]{20,}|do[opr]_v1_[a-f0-9]{64}|SG\.[\w\-]{16,}\.[\w\-]{30,}|\d{8,10}:AA[\w\-]{32,}"
     r"|tskey-[a-z]+-[A-Za-z0-9\-]{16,}|sbp_[a-f0-9]{40}|sb_secret_[\w\-]{20,}|cf(?:k|ut|at)_[A-Za-z0-9]{40,}|vc[pkiar]_[\w\-]{40,}|shp(?:at|ca|pa|ss)_[a-fA-F0-9]{32}|dapi[a-f0-9]{32}|lin_api_[A-Za-z0-9]{32,}|ntn_[A-Za-z0-9]{40,}|figd_[\w\-]{30,}|key-[a-f0-9]{32}"
     r"|eyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,})", "token in a provider's own format", None),
    ("webhook-url", "high", r"https://hooks\.slack\.com/(?:services|workflows)/[\w/]{20,}|https://(?:\w+\.)?discord(?:app)?\.com/api/webhooks/\d+/[\w\-]{40,}", "webhook address anyone can post to", None),
    ("url-password", "high", r"\b[a-z][a-z0-9+.\-]{1,20}://[^\s:/@'\"<>`]*:(?P<pw>[^\s@/'\"<>`]{3,})@[\w.\-]+", "password inside a URL", real_url_password),
    ("auth-header", "high", r"(?i)\b(?:bearer|authorization['\"]?\s*[:=]\s*['\"]?(?:basic|token|apikey)?)\s+['\"]?(?=[^\s'\"]*\d)[A-Za-z0-9._+/=\-]{20,}|\bcurl\b[^\n]*\s(?:-u|--user)\s+['\"]?[^\s:$'\"<]+:(?!\$|<)[^\s'\"$<]{4,}", "authorization with a value", None),
    ("credential-assignment", "high",
     r"(?P<key>" + SECRET_KEY + r")['\"]?\]?\s*(?:=>|:=|[:=])\s*(?:(?P<q>['\"`])(?P<quoted>[^'\"`\n]{6,200})(?P=q)|(?P<bare>[^\s'\"`,;<>]{6,200})(?=\s*(?:$|#|,|\\n)))", "credential with a value", real_value),
    ("private-host", "medium", r"(?i)(?<![\w.@\-])(?<!(?<![:/])/)(?!(?:self|this|path|cls|os|settings)\.)(?:[a-z0-9][a-z0-9\-]*\.)+(?:lan|local|internal|home|intranet|corp|home\.arpa|ts\.net)\b(?!\.\w|\(|\s*=[^=])", "internal hostname", None),
    ("private-ip", "medium",
     r"(?<![\d.])(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01])|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.\d{1,3}\.\d{1,3}(?![\d.]|/\d)|\bfd[0-9a-f]{2}:[0-9a-f]{1,4}:[0-9a-f:]{4,}", "private or tailnet address", None),
    ("home-path", "medium", r"(?:/home/|/Users/|[A-Za-z]:\\{1,2}Users\\{1,2})(?P<user>[A-Za-z_][\w.\-]*)", "home folder with a user name", real_user),
    ("home-path", "medium", r"(?<!\w)-(?:home|Users)-(?P<user>[a-z_][a-z0-9_]*)-[\w\-]+", "home folder in an agent's project name", real_user),
    ("iban", "medium", r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b", "bank account number", real_iban),
    ("email", "low", r"\b[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)*\.[A-Za-z]{2,}\b", "email address", real_mail),
    ("mac-address", "low", r"(?i)\b(?!(?:00:){5}|(?:ff:){5})(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b", "hardware address", None),
    ("secrets-setup", "low", r"(?i)\b(?:sops|keys\.txt|known_hosts)\b", "describes how secrets are kept", None),
]

# Files that shouldn't ship whatever they contain. Matched on the path, first hit wins.
RISKY_FILES = [
    ("high", r"(?:^|/)\.env(?:\.(?!example$|sample$|template$|dist$)[\w.\-]+)?$", "environment file"),
    ("high", r"(?:^|/)(?:id_(?:rsa|dsa|ecdsa|ed25519)|[^/]+\.(?:p12|pfx|jks|keystore|ppk|kdbx)|\.netrc|\.pgpass|\.htpasswd)$", "key or password store"),
    ("high", r"(?:^|/)\.claude/projects/.+\.jsonl$|(?:^|/)\.codex/sessions/|(?:^|/)\.aider\.chat\.history\.md$|(?:^|/)\.specstory/", "agent conversation log"),
    ("medium", r"(?:^|/)(?:\.claude/settings\.local\.json|\.mcp\.json|\.cursor/mcp\.json|CLAUDE\.local\.md|AGENTS\.override\.md|\.claude/(?:memory|agent-memory)/.+)$", "one person's agent settings or memory"),
    ("medium", r"(?:^|/)(?:\.npmrc|\.pypirc|\.git-credentials|credentials\.json|service[_-]?account[^/]*\.json|terraform\.tfstate[^/]*|[^/]+\.(?:pem|key|sqlite3?|db|dump|bak|har|pcap)|[^/]*(?:dump|backup|export|prod)[^/]*\.sql(?:\.gz)?)$", "often holds credentials or real data"),
    ("medium", r"(?:^|/)[^/]+\.(?:js|css|mjs|cjs)\.map$", "source map, can contain the original source"),
    ("low", r"(?:^|/)(?:\.DS_Store|Thumbs\.db|\.(?:bash|zsh|python|psql|mysql)_history|\.idea/workspace\.xml)$", "leftover of one machine"),
]
RISKY_FILES = [(sev, re.compile(rx, re.IGNORECASE), note) for sev, rx, note in RISKY_FILES]

SKIP_DIRS = {".git", "node_modules", "__pycache__"}
PICTURES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".tif", ".tiff", ".bmp", ".heic", ".avif"}
ARCHIVES = {".zip", ".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".jar", ".whl", ".vsix", ".epub", ".tar", ".tgz", ".gz", ".bz2", ".xz", ".mcpb", ".crx", ".apk"}
MAX_MEMBER = 50_000_000


def load_private_rules(path):
    rules = []
    if not os.path.isfile(path):
        return rules
    with open(path, encoding="utf-8") as fh:
        for n, raw in enumerate(fh, 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 1)
            try:
                if len(parts) != 2 or parts[0] not in SEV_RANK:
                    raise ValueError("want '<low|medium|high> <regex>'")
                rules.append(("private-term", parts[0], re.compile(parts[1]), "your private list", None))
            except (ValueError, re.error) as exc:
                sys.stderr.write(f"leak-scan: {path}:{n} ignored: {exc}\n")
    return rules


def first_words(rx):
    """The words a name list can start with, or None when the pattern is anything but a plain list.

    A list exported from a directory can hold thousands of names. Checking a line's words first and running the regex only when one fits is several times faster.
    """
    m = re.fullmatch(r"\(\?i\)(?:\\b|\(\?<!\[[^\]]*\]\))\(\?:(.*)\)(?:\\b|\(\?![^()]*\))", rx.pattern)
    if not m or re.search(r"[()\[\]{}*+?]", m.group(1)):
        return None
    words = set()
    for name in m.group(1).split("|"):
        first = re.match(r"[^\W_]+(?=$|\\\W|[^\w\\])", name)
        if not first:
            return None
        words.add(first.group(0).lower())
    return words


def split_identifiers(line):
    """BenchFooPanel becomes Bench Foo Panel, so a private name inside a code identifier is found."""
    line = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", line)
    return line.replace("_", " ")


class Scan:
    def __init__(self, floor, private, ocr=False):
        self.floor, self.ocr = SEV_RANK[floor], ocr
        generic = [(rid, sev, re.compile(rx), note, check) for rid, sev, rx, note, check in RULES]
        self.rules = [r for r in generic + private if SEV_RANK[r[1]] >= self.floor]
        self.starts = {id(r[2]): first_words(r[2]) for r in private}
        self.findings, self.look, self.skipped_dirs = [], [], {}
        self.stats = {"text": 0, "binary": 0, "unreadable": 0, "allowed_lines": 0}

    def add(self, where, line, rule, sev, note, match):
        self.findings.append({"file": where, "line": line, "rule": rule, "severity": sev, "note": note,
                              "match": match[:80] if sev != "high" or rule == "risky-file" else match[:12] + "..."})

    def name(self, path, where):
        """The path itself can leak: a client folder, a .env."""
        for sev, rx, note in RISKY_FILES:
            if rx.search(path.replace(os.sep, "/")):
                if SEV_RANK[sev] >= self.floor:
                    self.add(where, 0, "risky-file", sev, note, os.path.basename(path))
                break
        for rid, sev, rx, note, _ in self.rules:
            if rid == "private-term":
                m = rx.search(path) or rx.search(split_identifiers(path))
                if m:
                    self.add(where, 0, "private-term", sev, "your private list, in the file path", m.group(0))

    def text(self, text, where, binary=False):
        for n, line in enumerate(text.splitlines(), 1):
            if "ship-allow" in line:
                self.stats["allowed_lines"] += 1
                continue
            split = split_identifiers(line)
            words = set(re.findall(r"[^\W_]+", (line + " " + split).lower()))
            for rid, sev, rx, note, check in self.rules:
                starts = self.starts.get(id(rx))
                if starts is not None and words.isdisjoint(starts):
                    continue
                hit = next((m for m in rx.finditer(line) if not check or check(m)), None)
                if not hit and rid == "private-term":
                    hit = rx.search(split) if split != line else None
                if hit:
                    self.add(where, 0 if binary else n, rid, sev, note + (" (inside a binary file)" if binary else ""), hit.group(0))

    def data(self, raw, path, where):
        """One file's bytes, whatever they are."""
        ext = os.path.splitext(path)[1].lower()
        if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
            self.stats["text"] += 1
            return self.text(raw.decode("utf-16", errors="replace"), where)
        if b"\x00" not in raw[:8192] and ext not in PICTURES and ext != ".pdf":
            self.stats["text"] += 1
            return self.text(raw.decode("utf-8", errors="replace"), where)
        self.stats["binary"] += 1
        if ext in ARCHIVES and self.archive(raw, where):
            return None
        self.look.append(where)
        # Author names, paths and comments sit in binaries as plain strings.
        strings = [s.decode("ascii") for s in re.findall(rb"[\x20-\x7e]{8,}", raw)]
        strings += [s.decode("utf-16-le") for s in re.findall(rb"(?:[\x20-\x7e]\x00){8,}", raw)]
        self.text("\n".join(s for s in strings if re.search(r"[A-Za-z]{4}", s)), where, binary=True)
        if b"Exif\x00\x00" in raw[:65536] and re.search(rb"\x88\x25\x00\x04|\x25\x88\x04\x00", raw[:65536]) and self.floor <= 1:
            self.add(where, 0, "photo-location", "medium", "the picture may store where it was taken", "GPS block")
        if self.ocr and ext in PICTURES:
            out = subprocess.run(["tesseract", "stdin", "stdout"], input=raw, capture_output=True).stdout.decode("utf-8", "replace")
            self.text(out, where + " (text in the picture)", binary=True)
        return None

    def archive(self, raw, where):
        try:
            if zipfile.is_zipfile(io.BytesIO(raw)):
                with zipfile.ZipFile(io.BytesIO(raw)) as z:
                    members = [(i.filename, i.file_size, lambda i=i: z.read(i)) for i in z.infolist() if not i.is_dir()]
                    self.members(members, where)
            else:
                with tarfile.open(fileobj=io.BytesIO(raw)) as t:
                    members = [(i.name, i.size, lambda i=i: t.extractfile(i).read()) for i in t.getmembers() if i.isfile()]
                    self.members(members, where)
            return True
        except (zipfile.BadZipFile, tarfile.TarError, RuntimeError, OSError, EOFError):
            return False

    def members(self, members, where):
        for name, size, read in members:
            inner = f"{where}!{name}"
            self.name(name, inner)
            if size > MAX_MEMBER:
                self.look.append(inner)
            else:
                self.data(read(), name, inner)

    def tree(self, path):
        if os.path.isfile(path):
            files = [path]
        else:
            files = []
            for root, dirs, names in os.walk(path):
                for d in [d for d in dirs if d in SKIP_DIRS]:
                    self.skipped_dirs[d] = self.skipped_dirs.get(d, 0) + 1
                dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
                files += [os.path.join(root, n) for n in sorted(names)] + [os.path.join(root, d) for d in dirs if os.path.islink(os.path.join(root, d))]
        for f in files:
            rel = os.path.relpath(f, path) if os.path.isdir(path) else os.path.basename(f)
            self.name(rel, f)
            if os.path.islink(f):
                self.text(os.readlink(f), f + " (link target)")
                continue
            try:
                with open(f, "rb") as fh:
                    self.data(fh.read(), f, f)
            except OSError:
                self.stats["unreadable"] += 1
                self.look.append(f)

    def history(self, repo, ref):
        def git(*args, **kw):
            return subprocess.run(["git", "-C", repo, *args], capture_output=True, check=True, **kw).stdout
        objects = {}
        for line in git("rev-list", "--objects", ref).decode("utf-8", "replace").splitlines():
            sha, _, path = line.partition(" ")
            if path:
                objects.setdefault(sha, path)
        out = io.BytesIO(git("cat-file", "--batch", input="\n".join(objects).encode() + b"\n") if objects else b"")
        while header := out.readline().split():
            sha, kind, size = header[0].decode(), header[1], int(header[2])
            raw = out.read(size)
            out.read(1)
            if kind != b"blob":
                continue
            self.data(raw, objects[sha], f"{sha[:10]}:{objects[sha]}")
        # A renamed file keeps its content, so rev-list names it once. The old name needs its own look.
        for path in sorted(set(git("log", ref, "--format=", "--name-only", "-z", "--no-renames", "-m", "--root").decode("utf-8", "replace").replace("\n", "\0").split("\0")) - {""}):
            self.name(path, f"history:{path}")
        for entry in git("log", ref, "--format=%h%x00%B%n%an <%ae>%n%cn <%ce>%x01").decode("utf-8", "replace").split("\x01"):
            sha, _, body = entry.strip("\n").partition("\x00")
            self.text(body, f"commit {sha}")
        for tag in git("tag", "--merged", ref).decode().split():
            self.text(tag + "\n" + git("tag", "-l", "--format=%(contents)", tag).decode("utf-8", "replace"), f"tag {tag}")


def main():
    ap = argparse.ArgumentParser(description="Find private data before it is published.")
    ap.add_argument("path")
    ap.add_argument("--history", metavar="REF", help="PATH is a repository: scan everything reachable from REF")
    ap.add_argument("--severity", choices=tuple(SEV_RANK), default="medium", help="lowest severity to report")
    ap.add_argument("--ocr", action="store_true", help="read the text in pictures with tesseract")
    ap.add_argument("--all-folders", action="store_true", help="also read node_modules and the like, for a finished download")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--allow-no-private", action="store_true", help="scan with the generic rules only")
    ap.add_argument("--require-private", action="store_true", help=argparse.SUPPRESS)  # the default since 1.3.0, kept so older CI calls still run
    args = ap.parse_args()

    if not os.path.exists(args.path):
        ap.exit(2, f"path not found: {args.path}\n")
    if args.ocr and not shutil.which("tesseract"):
        ap.exit(2, "--ocr needs tesseract\n")
    source = os.environ.get("LEAK_SCAN_PRIVATE") or os.path.expanduser("~/.config/leak-scan/private-terms")
    private = load_private_rules(source)
    blind = not private
    if blind and (args.require_private or not args.allow_no_private):
        ap.exit(3, f"leak-scan: no private list at {source}, so names, clients and internal products would pass as clean.\n  write it: one 'medium (?i)\\bYourClient\\b' line per name\n  go on without it: --allow-no-private\n")

    if args.all_folders:
        SKIP_DIRS.clear()
    scan = Scan(args.severity, private, args.ocr)
    if args.history:
        try:
            scan.history(args.path, args.history)
        except subprocess.CalledProcessError as exc:
            ap.exit(2, exc.stderr.decode("utf-8", "replace"))
    else:
        scan.tree(args.path)
    unique = {(f["file"], f["line"], f["rule"], f["match"]): f for f in scan.findings}
    findings = sorted(unique.values(), key=lambda f: (-SEV_RANK[f["severity"]], f["file"], f["line"]))

    if args.json:
        print(json.dumps({"findings": findings, "count": len(findings), "layers": {"generic": len(RULES), "private": len(private), "private_source": source},
                          "read": scan.stats, "skipped_dirs": scan.skipped_dirs, "open_yourself": scan.look, "trustworthy": not blind}, indent=2))
        sys.exit(1 if findings else 0)
    print(f"leak-scan: {len(RULES)} generic rules, {len(private)} private; read {scan.stats['text']} text and {scan.stats['binary']} binary files")
    if blind:
        print("leak-scan: WARNING, no private list, so names and internal terms are not checked")
    if scan.skipped_dirs:
        print("leak-scan: NOT read: " + ", ".join(f"{n} {d}/ folder(s)" for d, n in sorted(scan.skipped_dirs.items())))
    if scan.stats["allowed_lines"]:
        print(f"leak-scan: {scan.stats['allowed_lines']} line(s) skipped by ship-allow")
    for f in findings:
        print(f"[{f['severity']:>6}] {f['file']}:{f['line']} {f['rule']}: {f['note']}\n         {f['match']!r}")
    if scan.look:
        print(f"leak-scan: open these {len(scan.look)} yourself, only their embedded text was read:")
        print("\n".join(f"           {p}" for p in scan.look[:20]) + (f"\n           and {len(scan.look) - 20} more" if len(scan.look) > 20 else ""))
    print(f"leak-scan: {len(findings) or 'no'} finding(s) at {args.severity} or above. A reader still has to look for what no pattern sees (references/patterns.md).")
    sys.exit(1 if findings else 0)


if __name__ == "__main__":
    main()
