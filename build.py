"""Offline Android SDK build. No downloads, device access or automatic key creation."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
APP = ROOT / "app"
OUT = ROOT / "dist"
VERSION = "1.2.0-beta.2"
VERSION_CODE = 4
NAME = "M8T-Toolkit-" + VERSION


def run(*args, capture=False):
    return subprocess.run([str(a) for a in args], check=True,
                          stdout=subprocess.PIPE if capture else None).stdout


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--sdk", default=os.environ.get("ANDROID_HOME"))
    cli.add_argument("--keystore", type=Path, help="Optional PKCS12, with matching key and store passwords")
    cli.add_argument("--alias", default="m8t")
    args = cli.parse_args()
    if not args.sdk:
        cli.error("Set ANDROID_HOME or supply --sdk")
    if args.keystore and (not args.keystore.is_file() or not os.getenv("M8T_KS_PASS")):
        cli.error("Signing needs --keystore and M8T_KS_PASS")
    sdk = Path(args.sdk).resolve()
    android = sdk / "platforms/android-33/android.jar"
    bt = sdk / "build-tools/34.0.0"
    exe = ".exe" if os.name == "nt" else ""
    aapt, align = bt / ("aapt2"+exe), bt / ("zipalign"+exe)
    signer, d8 = bt / "lib/apksigner.jar", bt / "lib/d8.jar"
    for dep in (android, aapt, align, signer, d8):
        if not dep.is_file():
            cli.error(f"Missing {dep}")
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        temp = Path(tmp)
        gen, classes, dex = temp/"gen", temp/"classes", temp/"dex"
        for folder in (gen, classes, dex):
            folder.mkdir()
        res, raw, aligned = temp/"resources.zip", temp/"base.apk", temp/"aligned.apk"
        run(aapt, "compile", "--dir", APP/"res", "-o", res)
        run(aapt, "link", "-o", raw, "-I", android, "--manifest", APP/"AndroidManifest.xml",
            "--java", gen, res)
        sources = sorted((APP/"src").rglob("*.java")) + sorted(gen.rglob("*.java"))
        run("javac", "-encoding", "UTF-8", "--release", "8", "-g:none", "-parameters", "-cp", android,
            "-d", classes, *sources)
        # Only production classes enter the DEX input.
        jar = temp/"app.jar"
        run("jar", "cf", jar, "-C", classes, ".")
        run("javac", "-encoding", "UTF-8", "--release", "8", "-cp", classes,
            "-d", classes, ROOT/"tests/ChecksTest.java")
        run("java", "-ea", "-cp", classes, "org.m8tcommunity.smooth.ChecksTest")
        run("java", "-cp", d8, "com.android.tools.r8.D8", "--release", "--lib", android,
            "--min-api", "29", "--output", dex, jar)
        with zipfile.ZipFile(raw, "a") as apk:
            apk.writestr(zipfile.ZipInfo("classes.dex"), (dex/"classes.dex").read_bytes(),
                         compress_type=zipfile.ZIP_DEFLATED)
        run(align, "-f", "4", raw, aligned)
        dest = OUT / (NAME + "-unsigned.apk")
        if args.keystore:
            signed = temp/"signed.apk"
            run("java", "-jar", signer, "sign", "--ks", args.keystore, "--ks-key-alias", args.alias,
                "--ks-pass", "env:M8T_KS_PASS", "--key-pass", "env:M8T_KS_PASS",
                "--v4-signing-enabled", "false", "--out", signed, aligned)
            run("java", "-jar", signer, "verify", "--verbose", "--print-certs", signed)
            dest = OUT / (NAME + ".apk")
            aligned = signed
        run(align, "-c", "4", aligned)
        info = run(aapt, "dump", "badging", aligned, capture=True)
        perms = run(aapt, "dump", "permissions", aligned, capture=True)
        if b"uses-permission" in perms or b"package: name='org.m8tcommunity.smooth'" not in info or \
                f"versionCode='{VERSION_CODE}'".encode("ascii") not in info or \
                f"versionName='{VERSION}'".encode("ascii") not in info or \
                b"launchable-activity: name='org.m8tcommunity.smooth.MainActivity'" not in info:
            raise RuntimeError("Unexpected Android manifest")
        with zipfile.ZipFile(aligned) as apk:
            if apk.testzip() or not apk.read("classes.dex").startswith(b"dex\n"):
                raise RuntimeError("Invalid APK")
        shutil.copyfile(aligned, dest)
        print(hashlib.sha256(dest.read_bytes()).hexdigest(), dest.name)


if __name__ == "__main__":
    main()
