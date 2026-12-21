#!/usr/bin/env python3
"""Compatibility entry point for v2.x maintainers.

The old two-pass writer could discard event 70 and recreate direct grants.
Refresh both compiled modules from the v3 data. Historical inventories in
docs/analysis are read-only. The release gate also checks the new selftest.
"""
import argparse

if __package__:
    from .generate_panel import build
    from .generate_selftest_effects import TARGET, render
    from .ocs.panel import sync
    from .ocs.projects import Compiler, verify_data
else:
    from generate_panel import build
    from generate_selftest_effects import TARGET, render
    from ocs.panel import sync
    from ocs.projects import Compiler, verify_data


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    verify_data()
    files = {**Compiler().compile(), **build(), TARGET: render()}
    sync(files, args.check)
    print(f"Verified {len(files)} v3 scripts and language files. No event menu grants rewards.")


if __name__ == "__main__":
    main()
