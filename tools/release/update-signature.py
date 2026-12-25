#!/usr/bin/env python3
"""The signature that the launcher asks for before it installs an update
(docs/RUNBOOK.md "Signing the updates").

  update-signature.py list <version>     ./publish -> ./update-list: what this release's packages are (pack.sh)
  update-signature.py key                UPDATE_SIGNING_KEY is one the launcher knows
  update-signature.py sign               ./update-list -> ./update-signatures, with UPDATE_SIGNING_KEY
  update-signature.py check <version>    ./publish holds a good signature for exactly its packages
  update-signature.py new-keys <dir>     a new key and its spare in <dir>, their public halves in update-keys.pem

One file per channel and version, `SpaceAdventure-<version>-<channel>.sig`:
the signature in base64 on the first line, and after it the text it is for,

  sunward-update-1 SpaceAdventure <channel>
  <Full|Delta> <version> <file name> <bytes> <SHA256>

client/launcher/Signed.cs reads it, so a change here is a change there.
ECDSA P-256 with SHA-256. Needs openssl. UPDATE_KEYS names other public keys,
for tests.
"""
import base64
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

CHANNELS = ("linux", "win")
KEYS = pathlib.Path(os.environ.get("UPDATE_KEYS") or
                    pathlib.Path(__file__).resolve().parents[2] / "client/launcher/update-keys.pem")
PUBLISH, LIST, SIGNED = map(pathlib.Path, ("publish", "update-list", "update-signatures"))


def die(why):
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::error title=update signature::{why}", file=sys.stderr)
    sys.exit(f"update-signature: {why}")


def openssl(*args, data=None):
    return subprocess.run(["openssl", *map(str, args)], input=data, capture_output=True)


def name(version, channel):
    return f"SpaceAdventure-{version}-{channel}"


def packages(version, channel):
    """The signed text: from the feed, and only if the files are what it says."""
    feed = PUBLISH / f"releases.{channel}.json"
    if not feed.is_file():
        die(f"no {feed}: pack.sh makes it")
    lines = []
    for a in json.loads(feed.read_text(encoding="utf-8-sig"))["Assets"]:
        if a["Version"] != version:
            continue
        f = PUBLISH / a["FileName"]
        if a["PackageId"] != "SpaceAdventure" or not re.fullmatch(r"[A-Za-z0-9._-]+", a["FileName"]) or not f.is_file():
            die(f"{feed} names {a['FileName']!r}, which is not one of our packages in {PUBLISH}")
        with f.open("rb") as data:
            digest = hashlib.file_digest(data, "sha256").hexdigest().upper()
        if (digest, f.stat().st_size) != (a["SHA256"], a["Size"]):
            die(f"{f} is not the file that {feed} describes")
        lines.append(f"{a['Type']} {version} {a['FileName']} {a['Size']} {digest}")
    if sum(line.startswith("Full ") for line in lines) != 1:
        die(f"{feed} does not name one full package of {version}")
    return "\n".join([f"sunward-update-1 SpaceAdventure {channel}", *sorted(lines)]) + "\n"


def make_list(version):
    LIST.mkdir(exist_ok=True)
    for c in CHANNELS:
        (LIST / f"{name(version, c)}.txt").write_text(packages(version, c), encoding="ascii", newline="\n")
    print(f"update-signature: listed {version}, not signed yet")


def public_keys():
    found = re.findall(r"-----BEGIN PUBLIC KEY-----.+?-----END PUBLIC KEY-----", KEYS.read_text(), re.S) if KEYS.is_file() else []
    if not found:
        die(f"no public keys in {KEYS}: RUNBOOK \"Signing the updates\"")
    return found


def good(body, signature, tmp):
    (tmp / "body").write_bytes(body)
    (tmp / "sig").write_bytes(signature)
    for key in public_keys():
        (tmp / "pub").write_text(key + "\n")
        if openssl("dgst", "-sha256", "-verify", tmp / "pub", "-signature", tmp / "sig", tmp / "body").returncode == 0:
            return True
    return False


def signer(tmp):
    """sign(body) with the key from the environment, once that is proved to be one launchers know."""
    secret = os.environ.get("UPDATE_SIGNING_KEY", "").replace("\r", "").strip()
    if not secret:
        die("UPDATE_SIGNING_KEY is not set in the production environment: RUNBOOK \"Signing the updates\"")
    file = tmp / "key" # the folder is ours alone, and gone afterwards
    file.write_text(secret + "\n")

    def sign(body):
        (tmp / "body").write_bytes(body)
        r = openssl("dgst", "-sha256", "-sign", file, tmp / "body")
        if r.returncode or not r.stdout:
            die("UPDATE_SIGNING_KEY is not a private key that openssl reads")
        if not good(body, r.stdout, tmp):
            die(f"UPDATE_SIGNING_KEY is not a key that launchers know ({KEYS.name}): they would refuse this release")
        return r.stdout

    sign(b"is this the key?")
    return sign


def sign_all(tmp):
    lists = sorted(LIST.glob("*.txt"))
    if len(lists) != len(CHANNELS):
        die(f"{LIST} holds {len(lists)} lists, not {len(CHANNELS)}")
    sign = signer(tmp)
    SIGNED.mkdir(exist_ok=True)
    for f in lists:
        body = f.read_bytes()
        (SIGNED / f"{f.stem}.sig").write_bytes(base64.b64encode(sign(body)) + b"\n" + body)
        print(f"update-signature: signed {f.stem}\n{body.decode()}", end="")


def check(version, tmp):
    for c in CHANNELS:
        f = PUBLISH / f"{name(version, c)}.sig"
        if not f.is_file():
            die(f"no {f}: launchers would refuse this release")
        first, _, body = f.read_bytes().partition(b"\n")
        try:
            signature = base64.b64decode(first, validate=True)
        except ValueError:
            die(f"{f} does not start with a signature")
        if not good(body, signature, tmp):
            die(f"{f} is not signed with a key that launchers know")
        if body.decode("ascii", "replace") != packages(version, c):
            die(f"{f} is signed for other packages than those in {PUBLISH}")
    print(f"update-signature: {version} is signed")


def new_keys(folder):
    folder = pathlib.Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    pems = [folder / "update-key.pem", folder / "update-key-spare.pem"]
    for f in pems:
        if f.exists():
            die(f"{f} is already there")
    public = ""
    for f in pems:
        r = openssl("genpkey", "-algorithm", "EC", "-pkeyopt", "ec_paramgen_curve:P-256")
        if r.returncode:
            die(r.stderr.decode())
        with open(os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
            out.write(r.stdout)
        public += openssl("pkey", "-in", f, "-pubout").stdout.decode().replace("\r", "")
    KEYS.write_text(public, newline="\n")
    print(f"update-signature: {pems[0]} is for GitHub, {pems[1]} for a safe place; {KEYS} has their public halves")


def main(args):
    with tempfile.TemporaryDirectory() as t:
        tmp = pathlib.Path(t)
        match args:
            case ["list", v]:
                make_list(v)
            case ["key"]:
                signer(tmp)
                print("update-signature: the key is one that launchers know")
            case ["sign"]:
                sign_all(tmp)
            case ["check", v]:
                check(v, tmp)
            case ["new-keys", folder]:
                new_keys(folder)
            case _:
                sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
