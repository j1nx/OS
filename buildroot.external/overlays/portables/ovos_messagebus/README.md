# ovos-messagebus OverlayFS workspace

This directory contains the persistent OverlayFS workspace for the
Layer 3 ovos-messagebus Buildroot build.

- `upper/`: writable OverlayFS layer containing Layer 3 changes.
- `work/`: OverlayFS internal work directory.
- `merged/`: OverlayFS mountpoint used as the Layer 3 Buildroot output view.

The Makefile manages these directories and performs all OverlayFS
mount and unmount operations inside the existing privileged Docker
builder started through `./scripts/enter.sh`.

Do not place source files, configuration files, or marker files in
`upper/`, `work/`, or `merged/`.
