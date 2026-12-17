# SPDX-License-Identifier: MIT
"""Build a local AAR, compile its consumer and run host tests. Never connects to a device."""
import argparse
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
NAME = "session-timers-0.1.0.aar"
ENTRY = "org/m8tcommunity/timers/SessionTimers.class"


def bundle(items):
    f = BytesIO()
    with ZipFile(f, "w") as z:
        for key, data in items:
            info = ZipInfo(key)
            info.create_system = 0
            z.writestr(info, data)
    return f.getvalue()


def text(file):
    return (ROOT / file).read_bytes().replace(b"\r\n", b"\n")


def publish(path, data):
    with path.open("xb") as f:
        f.write(data)
    print(path.name, sha256(data).hexdigest())


def build(output, sdk=None, probe=None):
    if (sdk is None) != (probe is None):
        raise ValueError("Use --sdk and --probe together")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        compile_java = ["javac", "-encoding", "UTF-8", "-proc:none", "--release", "8", "-Xlint:-options", "-g:source"]
        subprocess.run(compile_java + ["-d", work, ROOT / "SessionTimers.java"], check=True)
        jar = bundle([(ENTRY, (work / ENTRY).read_bytes()), ("META-INF/LICENSE", text("../LICENSE"))])
        aar = bundle([("AndroidManifest.xml", text("AndroidManifest.xml")), ("classes.jar", jar)])
        library = work / "classes.jar"
        with ZipFile(BytesIO(aar)) as z:
            library.write_bytes(z.read("classes.jar"))
        # The consumer gets only the JAR extracted from the AAR on its class path.
        tests = work / "tests"
        tests.mkdir()
        subprocess.run(compile_java + ["-cp", library, "-d", tests, ROOT / "SessionTimersTest.java"], check=True)
        subprocess.run(["java", "-cp", os.pathsep.join(map(str, [tests, library])), "SessionTimersTest"],
                       check=True, timeout=30)
        if sdk:
            platform = sdk / "platforms/android-33/android.jar"
            compiler = sdk / "build-tools/34.0.0/lib/d8.jar"
            subprocess.run(compile_java + ["-cp", os.pathsep.join(map(str, [library, platform, tests])),
                                           "-d", tests, ROOT / "SessionProbe.java"], check=True)
            inputs = work / "inputs.jar"
            inputs.write_bytes(bundle([(p.name, p.read_bytes()) for p in sorted(tests.glob("*.class"))]))
            subprocess.run(["java", "-cp", compiler, "com.android.tools.r8.D8", "--release", "--lib", platform,
                            "--min-api", "33", "--output", work, library, inputs], check=True)
            dex = (work / "classes.dex").read_bytes()
            if not dex.startswith(b"dex\n") or b"Lorg/m8tcommunity/timers/SessionTimers;" not in dex:
                raise ValueError("Missing library")
            publish(probe, bundle([("classes.dex", dex)]))
        publish(output, aar)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(NAME))
    parser.add_argument("--probe", type=Path, help="Also build a separate Android 13 test DEX JAR")
    parser.add_argument("--sdk", type=Path)
    args = parser.parse_args()
    build(args.output, args.sdk, args.probe)
