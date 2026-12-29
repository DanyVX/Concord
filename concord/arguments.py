"""Exact, single-use CLI options with non-reflecting diagnostics."""
import argparse
import json
import re
import sys

from .board import BoardError


class Parser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        # Subparsers also construct this class.
        super().__init__(*args, allow_abbrev=False, **kwargs)

    def parse_args(self, args=None, namespace=None):
        # All Concord entry points use scalar options. Avoid last-value-wins
        # behavior for approvals, paths, filters, models, fingerprints and SHAs.
        argv = list(sys.argv[1:] if args is None else args)
        seen = set()
        for token in argv:
            if token == "--":
                break
            if token.startswith("--"):
                name = token.partition("=")[0]
                if name in seen:
                    raise BoardError("INVALID_ARGUMENT", "Supply each option once. Use --help for usage.")
                seen.add(name)
        return super().parse_args(argv, namespace)

    def error(self, message):
        # argparse can include a verbatim prompt, path or token in its message.
        missing = re.fullmatch(r"the following arguments are required: ([-a-z_, ]+)", message)
        if missing:
            hint = "Supply " + missing[1] + "."
        else:
            hint = "Check the command, full option names and required values."
        raise BoardError("INVALID_ARGUMENT", hint + " Use --help for usage.")


def argument_error(exc):
    """Only for entry points whose errors always use JSON on stderr."""
    print(json.dumps({"error": exc.code, "message": str(exc)}), file=sys.stderr)
    return 2
