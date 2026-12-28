"""Build the G2B app for Android (10 or newer) with the tools of the Android SDK alone: no Gradle, no library, nothing is downloaded.

  python mobile/build_apk.py            -> suite/static/g2b.apk, offered on the first page of the application, with its version in g2b.json
  python mobile/build_apk.py --test http://192.168.1.5:8100      -> ../G2B_test.apk, which opens without a code. Only for a server started with --phone-open

On Windows a double-click on mobile/build_apk.bat does the same.

Needs JDK 17 (JAVA_HOME) and the Android SDK (ANDROID_HOME) with a platform and build tools; without these two names it looks in the usual folders. The key that signs the app is made at the first build and
kept outside this repository (../android_key, or G2B_KEYS). Keep it: a phone accepts a newer version only with the same key.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "suite" / "static" / "g2b.apk"
KEYS = Path(os.environ.get("G2B_KEYS") or HERE.parents[1] / "android_key")
VERSION, NAME, OLDEST, MADE_FOR = "5", "1.4", "29", "34"  # a new build for the phones needs a higher VERSION


def run(*args, **more) -> None:
    r = subprocess.run([str(a) for a in args], capture_output=True, text=True, **more)
    if r.returncode:
        sys.exit(f"{Path(str(args[0])).name} failed:\n{r.stdout}\n{r.stderr}")


def newest(folder: Path) -> Path:
    found = sorted(folder.iterdir(), key=lambda p: [int(x) for x in p.name.replace("android-", "").split(".") if x.isdigit()]) if folder.is_dir() else []
    return found[-1] if found else sys.exit(f"Not found: {folder}")


def home(name: str, inside: str, places: list[Path]) -> Path:
    """The folder in the environment, else the first usual place that holds the file."""
    exe = ".exe" if os.name == "nt" and inside.startswith("bin/") else ""
    given = os.environ.get(name)
    for p in ([Path(given)] if given else []) + places:
        if (p / (inside + exe)).exists():
            return p
    sys.exit(f"{name} is not set, and nothing was found in the usual folders")


def usual() -> tuple[Path, Path]:
    programs, local = Path(os.environ.get("ProgramFiles", "/usr/lib/jvm")), Path(os.environ.get("LOCALAPPDATA", Path.home()))
    found = [p for f in ("Eclipse Adoptium", "Java", "Microsoft", ".") if (programs / f).is_dir() for p in sorted((programs / f).glob("*17*"), reverse=True)]
    return (home("ANDROID_HOME", "platforms", [local / "Android" / "Sdk", Path.home() / "Android" / "Sdk", programs / "Android" / "Sdk"]),
            home("JAVA_HOME", "bin/javac", found + [programs / "Android" / "Android Studio" / "jbr"]))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--test", metavar="ADDRESS", help="address of the server, written into an app for a test")
    test = ap.parse_args().test
    if test and not re.fullmatch(r"https?://[\w.-]+(:\d+)?", test):
        sys.exit("The address looks like http://192.168.1.5:8100")
    out = HERE.parents[1] / "G2B_test.apk" if test else OUT
    sdk, java = usual()
    java = java / "bin"
    tools, jar, exe = newest(sdk / "build-tools"), newest(sdk / "platforms") / "android.jar", ".exe" if os.name == "nt" else ""
    KEYS.mkdir(parents=True, exist_ok=True)
    store, word = KEYS / "g2b.p12", KEYS / "password.txt"
    if not store.exists():
        word.write_text(secrets.token_urlsafe(24), encoding="ascii")
        run(java / f"keytool{exe}", "-genkeypair", "-keystore", store, "-storetype", "PKCS12", "-alias", "g2b", "-keyalg", "RSA", "-keysize", "3072", "-validity", "10000", "-dname", "CN=G2B", "-storepass:file", word)
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        shutil.copytree(HERE / "res", t / "res")
        if test:
            (t / "res" / "values").mkdir()
            (t / "res" / "values" / "strings.xml").write_text(f'<resources><string name="test_server" translatable="false">{test}</string></resources>', encoding="utf-8")
        run(tools / f"aapt2{exe}", "compile", "--dir", t / "res", "-o", t / "res.zip")
        run(tools / f"aapt2{exe}", "link", "-I", jar, "--manifest", HERE / "AndroidManifest.xml", "--min-sdk-version", OLDEST, "--target-sdk-version", MADE_FOR, "--version-code", VERSION, "--version-name", NAME, "--java", t / "gen", "-o", t / "bare.apk", t / "res.zip")
        run(java / f"javac{exe}", "-nowarn", "-Xlint:-options", "-encoding", "UTF-8", "-source", "8", "-target", "8", "-bootclasspath", jar, "-classpath", tools / "core-lambda-stubs.jar", "-d", t / "classes", *(HERE / "src").rglob("*.java"), *(t / "gen").rglob("*.java"))
        (t / "dex").mkdir()
        run(java / f"java{exe}", "-cp", tools / "lib" / "d8.jar", "com.android.tools.r8.D8", "--release", "--min-api", OLDEST, "--lib", jar, "--output", t / "dex", *(t / "classes").rglob("*.class"))
        with zipfile.ZipFile(t / "bare.apk", "a", zipfile.ZIP_DEFLATED) as z:
            z.write(t / "dex" / "classes.dex", "classes.dex")
        run(tools / f"zipalign{exe}", "-f", "4", t / "bare.apk", t / "even.apk")
        run(java / f"java{exe}", "-jar", tools / "lib" / "apksigner.jar", "sign", "--ks", store, "--ks-pass", f"file:{word}", "--out", t / "g2b.apk", t / "even.apk")
        run(java / f"java{exe}", "-jar", tools / "lib" / "apksigner.jar", "verify", "--min-sdk-version", OLDEST, t / "g2b.apk")
        shutil.copyfile(t / "g2b.apk", out)
    if not test:  # the first page shows this version; written last, so it never promises an app that was not built
        OUT.with_suffix(".json").write_text(json.dumps({"version": NAME, "code": int(VERSION), "built": datetime.date.today().isoformat(), "size": out.stat().st_size, "rings": True}), encoding="utf-8")
    print(f"G2B {NAME}: {out}  {out.stat().st_size / 1000:.0f} kB")


if __name__ == "__main__":
    main()
