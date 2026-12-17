"""Build M8T Quick offline with Android SDK 33 and Build Tools 34.0.0."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parent
APP = ROOT / "app"
OUT = ROOT / "dist"
MANIFEST = APP / "AndroidManifest.xml"
PACKAGE = "org.m8tcommunity.quick"
VERSION = "0.2.0"
ANDROID = "{http://schemas.android.com/apk/res/android}"


def run(*cmd, signing=False):
    env = os.environ.copy()
    if not signing:
        env.pop("M8T_KS_PASS", None)
    return subprocess.run([str(arg) for arg in cmd], check=True, env=env,
                          stdout=subprocess.PIPE).stdout


def check_manifest():
    root = ET.parse(MANIFEST).getroot()
    permissions = [e.get(ANDROID + "name") for e in root if e.tag.startswith("uses-permission")]
    if root.get("package") != PACKAGE or permissions != ["android.permission.POST_NOTIFICATIONS"]:
        raise ValueError("Unexpected package or requested permissions")
    if any(e.get(ANDROID + "name") == "android.intent.category.HOME"
           for e in root.findall(".//intent-filter/category")):
        raise ValueError("M8T Quick must not register as a home screen")

    expected = {"PanelActivity": "activity", "DirectActivity": "activity"}
    for component in root.findall("application/*"):
        if component.tag not in ("activity", "activity-alias", "service", "receiver", "provider"):
            continue
        name = component.get(ANDROID + "name", "")
        if name.startswith(PACKAGE + "."):
            name = name[len(PACKAGE):]
        if (not name.startswith(".") or expected.pop(name[1:], None) != component.tag or
                component.get(ANDROID + "exported") != ("true" if name == ".PanelActivity" else "false")):
            raise ValueError("Unexpected component or visibility")
        filters = component.findall("intent-filter")
        if name == ".DirectActivity":
            if filters or component.get(ANDROID + "taskAffinity") != "":
                raise ValueError("Direct activity must be isolated and private")
            continue
        if len(filters) != 1:
            raise ValueError("Expected one launcher filter")
        entries = [(e.tag, e.get(ANDROID + "name")) for e in filters[0]]
        if sorted(entries) != [("action", "android.intent.action.MAIN"),
                               ("category", "android.intent.category.LAUNCHER")]:
            raise ValueError("PanelActivity must be the sole MAIN/LAUNCHER activity")
    if expected:
        raise ValueError("Missing components: " + ", ".join(sorted(expected)))


def compile_app(work, gen, android, d8):
    classes, dex = work / "classes", work / "dex"
    classes.mkdir()
    dex.mkdir()
    javac = ("javac", "-encoding", "UTF-8", "--release", "8", "-g:none",
             "-parameters", "-proc:none", "-Xlint:-options")
    sources = [p for base in (APP / "src", gen)
               for p in sorted(base.rglob("*.java"), key=lambda f: f.as_posix())]
    run(*javac, "-cp", android, "-d", classes, *sources)
    for name in ("PanelActivity", "ShortcutNotice", "DirectActivity"):
        if not (classes / PACKAGE.replace(".", "/") / (name + ".class")).is_file():
            raise ValueError("Missing class " + name)

    # Stable entry order and ZIP timestamps keep temporary build paths and mtimes out.
    jar = work / "app.jar"
    with zipfile.ZipFile(jar, "x") as z:
        for f in sorted(classes.rglob("*.class"), key=lambda p: p.as_posix()):
            z.writestr(zipfile.ZipInfo(f.relative_to(classes).as_posix()), f.read_bytes())

    tests = work / "tests"
    tests.mkdir()
    for case in ("CatalogTest", "RowPolicyTest"):
        run(*javac, "-cp", classes, "-d", tests, ROOT / "tests" / (case + ".java"))
        run("java", "-ea", "-cp", os.pathsep.join(map(str, (tests, classes))), PACKAGE + "." + case)

    run("java", "-cp", d8, "com.android.tools.r8.D8", "--release", "--lib", android,
        "--min-api", "33", "--output", dex, jar)
    if list(dex.glob("*.dex")) != [dex / "classes.dex"]:
        raise ValueError("Expected one DEX file")
    data = (dex / "classes.dex").read_bytes()
    if not data.startswith(b"dex\n"):
        raise ValueError("Invalid DEX")
    return data


def verify(apk, aapt, align, data):
    run(align, "-c", "4", apk)
    info = run(aapt, "dump", "badging", apk).decode("utf-8")
    expected = (f"package: name='{PACKAGE}'", "versionCode='2'", f"versionName='{VERSION}'",
                "sdkVersion:'33'", "targetSdkVersion:'33'",
                f"launchable-activity: name='{PACKAGE}.PanelActivity'")
    if (not all(item in info for item in expected) or
            [line.strip() for line in run(aapt, "dump", "permissions", apk).splitlines()
             if b"uses-permission" in line] != [b"uses-permission: name='android.permission.POST_NOTIFICATIONS'"]):
        raise ValueError("Unexpected APK identity, SDK, entry point or permissions")
    with zipfile.ZipFile(apk) as z:
        if (z.testzip() or [n for n in z.namelist() if n.endswith(".dex")] != ["classes.dex"]
                or z.read("classes.dex") != data):
            raise ValueError("APK integrity check failed")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--sdk", default=os.environ.get("ANDROID_HOME"))
    cli.add_argument("--keystore", type=Path, help="Optional local keystore using M8T_KS_PASS")
    cli.add_argument("--alias", default="m8t")
    args = cli.parse_args()
    if not args.sdk:
        cli.error("Supply --sdk or set ANDROID_HOME")
    if args.keystore and (not args.keystore.is_file() or not os.getenv("M8T_KS_PASS")):
        cli.error("Signing needs --keystore and M8T_KS_PASS")
    sdk = Path(args.sdk).resolve()
    android = sdk / "platforms/android-33/android.jar"
    bt = sdk / "build-tools/34.0.0"
    ext = ".exe" if os.name == "nt" else ""
    aapt, align = bt / ("aapt2" + ext), bt / ("zipalign" + ext)
    d8, signer = bt / "lib/d8.jar", bt / "lib/apksigner.jar"
    for item in [android, aapt, align, d8] + ([signer] if args.keystore else []):
        if not item.is_file():
            cli.error(f"Missing {item}")
    check_manifest()
    OUT.mkdir(exist_ok=True)
    dest = OUT / ("M8T-Quick-" + VERSION + ("" if args.keystore else "-unsigned") + ".apk")
    with tempfile.TemporaryDirectory(dir=OUT) as temp:
        work = Path(temp)
        gen = work / "gen"
        gen.mkdir()
        res, raw, apk = work / "resources.zip", work / "raw.apk", work / "aligned.apk"
        run(aapt, "compile", "--dir", APP / "res", "-o", res)
        run(aapt, "link", "-o", raw, "-I", android, "--manifest", MANIFEST, "--java", gen, res)
        data = compile_app(work, gen, android, d8)
        with zipfile.ZipFile(raw, "a") as z:
            z.writestr(zipfile.ZipInfo("classes.dex"), data)
        run(align, "-f", "4", raw, apk)
        if args.keystore:
            signed = work / "signed.apk"
            run("java", "-jar", signer, "sign", "--ks", args.keystore, "--ks-key-alias", args.alias,
                "--ks-pass", "env:M8T_KS_PASS", "--key-pass", "env:M8T_KS_PASS",
                "--v4-signing-enabled", "false", "--out", signed, apk, signing=True)
            run("java", "-jar", signer, "verify", "--verbose", signed)
            apk = signed
        verify(apk, aapt, align, data)
        apk.replace(dest)
        print(hashlib.sha256(dest.read_bytes()).hexdigest(), dest.name)


if __name__ == "__main__":
    main()
