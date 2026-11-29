"""Strict test gate for the supported CI environment."""
import shutil
import sys
import unittest


def main():
    if sys.platform != "linux" or not shutil.which("git"):
        print("CI requires Linux and Git.", file=sys.stderr)
        return 1
    suite = unittest.defaultTestLoader.discover("tests")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.skipped:
        print(f"Unexpected skipped tests in supported CI: {len(result.skipped)}", file=sys.stderr)
    return 0 if result.testsRun and result.wasSuccessful() and not result.skipped else 1


if __name__ == "__main__":
    raise SystemExit(main())
