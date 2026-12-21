#!/usr/bin/env python3
"""Regenerate the decision GUI, the routing script and both language files."""
import argparse

if __package__:
    from .ocs.construction import construction
    from .ocs.core import opening
    from .ocs.forces import agency, forces
    from .ocs.government import government
    from .ocs.tech import technology
    from .ocs.panel import Panel, sync
    from .ocs.project_ui import projects
    from .ocs.legacy import legacy
else:
    from ocs.construction import construction
    from ocs.core import opening
    from ocs.forces import agency, forces
    from ocs.government import government
    from ocs.tech import technology
    from ocs.panel import Panel, sync
    from ocs.project_ui import projects
    from ocs.legacy import legacy


def build():
    u = Panel()
    stock, reason = opening(u)
    technology(u)
    forces(u, stock, reason)
    agency(u)
    files = construction(u)
    government(u)
    projects(u)
    files.update(legacy(u))
    return {**u.render(), **files}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    files = build()
    sync(files, args.check)
    print(f"OCS panel: {len(files)} files verified.")


if __name__ == "__main__":
    main()
