"""Build Frame Lab and the independent DEX observer offline. No ADB, downloads or key generation."""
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
PACKAGE = "org.m8tcommunity.framebench"
VERSION = "0.2.0"


def run(*cmd):
    return subprocess.run([str(arg) for arg in cmd], check=True, stdout=subprocess.PIPE).stdout


def dex(work, name, sources, android, compiler):
    tmp = work / name
    tmp.mkdir()
    classes = tmp / "classes"
    classes.mkdir()
    run("javac", "-encoding", "UTF-8", "--release", "8", "-g:source", "-parameters", "-proc:none",
        "-Xlint:-options", "-cp", android, "-d", classes, *sources)
    jar = tmp / "source.jar"
    with zipfile.ZipFile(jar, "x") as target:
        for f in sorted(classes.rglob("*.class")):
            target.writestr(zipfile.ZipInfo(f.relative_to(classes).as_posix()), f.read_bytes())
    run("java", "-cp", compiler, "com.android.tools.r8.D8", "--release", "--lib", android,
        "--min-api", "33", "--output", tmp, jar)
    data = (tmp / "classes.dex").read_bytes()
    if not data.startswith(b"dex\n"):
        raise ValueError("Malformed DEX output")
    return data


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--sdk", default=os.environ.get("ANDROID_HOME"))
    cli.add_argument("--output", type=Path, default=ROOT / "dist")
    cli.add_argument("--keystore", type=Path, help="Optional local PKCS12 using FRAME_LAB_PASS")
    cli.add_argument("--alias", default="framelab")
    args = cli.parse_args()
    if not args.sdk:
        cli.error("Supply --sdk or set ANDROID_HOME")
    if args.keystore and (not args.keystore.is_file() or not os.getenv("FRAME_LAB_PASS")):
        cli.error("Check --keystore and FRAME_LAB_PASS")
    sdk = Path(args.sdk).resolve()
    android = sdk / "platforms/android-33/android.jar"
    bt = sdk / "build-tools/34.0.0"
    ext = ".exe" if os.name == "nt" else ""
    aapt = bt / ("aapt2" + ext)
    align = bt / ("zipalign" + ext)
    signer, compiler = bt / "lib/apksigner.jar", bt / "lib/d8.jar"
    for item in [android, aapt, align, signer, compiler]:
        if not item.is_file():
            cli.error(f"Missing {item}")
    args.output.mkdir(parents=True, exist_ok=True)
    stem = "M8T-Frame-Lab-" + VERSION + ("" if args.keystore else "-unsigned")
    targets = [args.output / (stem+".apk"), args.output / "CoreWindow.jar"]
    if any(f.exists() for f in targets):
        cli.error("Use a new output directory")
    with tempfile.TemporaryDirectory(dir=args.output) as temp:
        work = Path(temp)
        app = dex(work, "app", sorted(APP.glob("*.java")), android, compiler)
        observer = dex(work, "probe", [ROOT/"CoreWindow.java"], android, compiler)
        jar = work / "CoreWindow.jar"
        with zipfile.ZipFile(jar, "x") as z:
            z.writestr(zipfile.ZipInfo("classes.dex"), observer)
        res = work / "resources.zip"
        raw, apk = work / "raw.apk", work / "aligned.apk"
        run(aapt, "compile", "--dir", APP/"res", "-o", res)
        run(aapt, "link", "-o", raw, "-I", android, "--manifest", APP/"AndroidManifest.xml", res)
        with zipfile.ZipFile(raw, "a") as z:
            z.writestr(zipfile.ZipInfo("classes.dex"), app)
        run(align, "-f", "4", raw, apk)
        if args.keystore:
            signed = work / "signed.apk"
            run("java", "-jar", signer, "sign", "--ks", args.keystore, "--ks-key-alias", args.alias,
                "--ks-pass", "env:FRAME_LAB_PASS", "--key-pass", "env:FRAME_LAB_PASS",
                "--v4-signing-enabled", "false", "--out", signed, apk)
            run("java", "-jar", signer, "verify", "--verbose", signed)
            apk = signed
        run(align, "-c", "4", apk)
        info = run(aapt, "dump", "badging", apk).decode()
        if ("launchable-activity: name='" + PACKAGE + ".DashboardActivity'" not in info or
                "versionName='" + VERSION + "'" not in info or "sdkVersion:'33'" not in info or
                b"uses-permission" in run(aapt, "dump", "permissions", apk)):
            raise ValueError("Unexpected version, entry point or permissions")
        for f, expected in [(apk, app), (jar, observer)]:
            with zipfile.ZipFile(f) as z:
                if z.testzip() or z.read("classes.dex") != expected:
                    raise ValueError("Archive verification failed")
        for source, path in zip([apk, jar], targets):
            with source.open("rb") as src, path.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            print(hashlib.sha256(path.read_bytes()).hexdigest(), path.name)


if __name__ == "__main__":
    main()
