"""Offline byte comparison for the Shanling M8T V1.76 international ZIP."""

import hashlib
import os
from pathlib import Path
import stat
import sys


# Measured by this project on a reference download. Not a vendor attestation.
SIZE = 1_269_452_465
SHA256 = "035008eab39666a3c26843aee2fa1dc339ec9df5d9246a89d6a6525f81f53df2"
BLOCK = 1024 * 1024
USAGE = 'python -B firmware/verify.py "path/to/Shanling-M8T-V1.76.zip"'


def verify(path):
    """Return a status code and a path-free result. Never open the archive as ZIP."""
    path = Path(path)
    if path.suffix.lower() != ".zip" or path.name.lower().startswith("m8t-toolkit"):
        return 2, "Select the original M8T V1.76 firmware ZIP. Exclude toolkit files."
    if str(path).startswith(("\\\\", "//")):
        return 2, "Choose a local file."
    try:
        if not stat.S_ISREG(path.stat().st_mode):
            return 2, "Choose a regular file."
        with path.open("rb") as stream:
            initial = os.fstat(stream.fileno())
            if initial.st_size != SIZE:
                return 1, f"MISMATCH  {initial.st_size} bytes (expected {SIZE})."
            digest = hashlib.sha256()
            remaining = SIZE
            while remaining:
                block = stream.read(min(BLOCK, remaining))
                if not block:
                    return 2, "Read interrupted. Check the completed download again."
                digest.update(block)
                remaining -= len(block)
            final = path.stat()
            if (stream.read(1) or not os.path.samestat(initial, final)
                    or (initial.st_size, initial.st_mtime_ns) != (final.st_size, final.st_mtime_ns)):
                return 2, "File changed during verification. Retry after download completes."
    except (OSError, ValueError, OverflowError):
        return 2, "Cannot read this file. Check its location and permissions."
    actual = digest.hexdigest()
    if actual != SHA256:
        return 1, "MISMATCH  SHA-256 " + actual
    return 0, (f"MATCH  M8T V1.76 international reference\n{SIZE} bytes\nSHA-256 {actual}"
               "\nProject measurement only. This does not verify a vendor signature.")


def main(args):
    if args in (["-h"], ["--help"]):
        print(USAGE)
        return 0
    if len(args) != 1:
        print(USAGE)
        return 2
    try:
        code, message = verify(args[0])
    except KeyboardInterrupt:
        code, message = 2, "Verification cancelled."
    print(message)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
