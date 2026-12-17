"""Optional offline build of the Android 13 shell benchmark. Never connects to a device."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent


def build(sdk, output, *, slack=False):
    name = "SlackCheck" if slack else "TimerCheck"
    platform = sdk / "platforms/android-33/android.jar"
    compiler = sdk / "build-tools/34.0.0/lib/d8.jar"
    if not all(p.is_file() for p in (platform, compiler)):
        raise SystemExit("Android SDK Platform 33 and Build-Tools 34.0.0 required")
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        classes = work / "java"
        classes.mkdir()
        inputs = work / "classes.jar"
        subprocess.run(["javac", "-encoding", "UTF-8", "--release", "8", "-Xlint:-options",
                        "-g:source", "-parameters", "-proc:none", "-cp", platform, "-d", classes,
                        ROOT / (name + ".java")], check=True)
        with zipfile.ZipFile(inputs, "w") as jar:
            for item in sorted(classes.glob(name + "*.class")):
                jar.writestr(zipfile.ZipInfo(item.name), item.read_bytes())
        subprocess.run(["java", "-cp", compiler, "com.android.tools.r8.D8", "--release",
                        "--lib", platform, "--min-api", "33", "--output", work, inputs], check=True)
        dex = (work / "classes.dex").read_bytes()
        if not dex.startswith(b"dex\n"):
            raise SystemExit("DEX not recognized")
        with zipfile.ZipFile(output, "x") as jar:
            jar.writestr(zipfile.ZipInfo("classes.dex"), dex)
    print(output, hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", type=Path, required=True)
    parser.add_argument("--slack", action="store_true", help="Build the separate timer slack control")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    target = args.output or Path("SlackCheck.jar" if args.slack else "TimerCheck.jar")
    build(args.sdk.resolve(), target, slack=args.slack)
