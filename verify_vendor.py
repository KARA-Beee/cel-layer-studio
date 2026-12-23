"""Check the local text animation distribution before executing it."""
import hashlib
from pathlib import Path
import re
import sys

VENDOR = Path(__file__).resolve().parent / "vendor" / "text-animation"


class VendorVerificationError(Exception):
    pass


def verify_vendor(vendor_dir=None):
    root = Path(vendor_dir) if vendor_dir is not None else VENDOR
    manifest = root / "SHA256SUMS"
    try:
        if root.is_symlink() or manifest.is_symlink() or not manifest.is_file():
            raise VendorVerificationError("Invalid vendor root or SHA256SUMS")
        expected = {}
        for line in manifest.read_text("utf-8").splitlines():
            match = re.fullmatch(r"([a-f0-9]{64})  ([\w./-]+)", line)
            if not match or ".." in line or match[2] in expected:
                raise VendorVerificationError(f"Invalid SHA256SUMS entry: {line}")
            expected[match[2]] = match[1]
        if not expected:
            raise VendorVerificationError("Empty SHA256SUMS")

        allowed = set(expected) | {"README.md", "SHA256SUMS"}

        def walk(folder):
            for path in folder.iterdir():
                name = path.relative_to(root).as_posix()
                if path.is_symlink():
                    raise VendorVerificationError(f"Vendor symlink: {name}")
                if path.is_dir():
                    walk(path)
                elif not path.is_file() or name not in allowed:
                    raise VendorVerificationError(f"Unexpected vendor file: {name}")
                elif name in expected:
                    checksum = expected.pop(name)
                    if hashlib.sha256(path.read_bytes()).hexdigest() != checksum:
                        raise VendorVerificationError(f"SHA-256 mismatch: {name}")

        walk(root)
        if expected:
            raise VendorVerificationError(f"Missing vendor files: {', '.join(expected)}")
    except (OSError, UnicodeError) as exc:
        raise VendorVerificationError(str(exc)) from exc


if __name__ == "__main__":
    try:
        verify_vendor()
    except VendorVerificationError as exc:
        sys.exit(str(exc))
    print("Vendor files verified")
