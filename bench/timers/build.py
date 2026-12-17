"""Optional offline build of the Android 13 shell benchmark. Never connects to a device."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent


def build(sdk, output, *, slack=False, queue=False, pulse=False):
    name = "SlackCheck" if slack else "TimerCheck"
    if pulse:
        name = "Pulse"
    if sum((slack, queue, pulse)) > 1:
        raise ValueError("Choose one benchmark")
    files = ["Stress.java", "QueueMeter.java"] if queue else [name + ".java"]
    platform = sdk / "platforms/android-33/android.jar"
    compiler = sdk / "build-tools/34.0.0/lib/d8.jar"
    if not all(p.is_file() for p in (platform, compiler)):
        raise SystemExit("Android SDK Platform 33 and Build-Tools 34.0.0 required")
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        classes = work / "java"
        classes.mkdir()
        inputs = work / "classes.jar"
        subprocess.run(["javac", "-encoding", "UTF-8", "--release", "11" if queue or pulse else "8", "-Xlint:-options",
                        "-g:source", "-parameters", "-proc:none", "-cp", platform, "-d", classes,
                        *(ROOT / file for file in files)], check=True)
        with zipfile.ZipFile(inputs, "w") as jar:
            for item in sorted(classes.glob("*.class")):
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
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--pulse", action="store_true", help="Build one-second periodic controls")
    mode.add_argument("--queue", action="store_true", help="Build the unmodified platform queue controls")
    mode.add_argument("--slack", action="store_true", help="Build the separate timer slack control")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    normal = "SlackCheck" if args.slack else "TimerCheck"
    name = "Pulse" if args.pulse else ("QueueMeter" if args.queue else normal)
    target = args.output or Path(name + ".jar")
    build(args.sdk.resolve(), target, slack=args.slack, queue=args.queue, pulse=args.pulse)
