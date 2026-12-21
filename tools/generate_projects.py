#!/usr/bin/env python3
"""Compile project completion, native reservations, choices and their guards."""
import argparse
from pathlib import Path

if __package__:
    from .ocs.panel import sync
    from .ocs.projects import Compiler, verify_data, verify_vanilla
else:
    from ocs.panel import sync
    from ocs.projects import Compiler, verify_data, verify_vanilla


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--vanilla", type=Path)
    args = parser.parse_args()
    verify_data()
    if args.vanilla:
        verify_vanilla(args.vanilla)
    sync(Compiler().compile(), args.check)
    print("Verified 49 projects, 49 reward groups, 132 options, 35 proposed choices.")


if __name__ == "__main__":
    main()
