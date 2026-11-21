# Mkosi subimages and Layer 3 payloads

Each image under this directory may declare a Buildroot-backed Layer 3 payload
through three `[Build] Environment` entries:

```ini
Environment=OVOS_BUILDROOT_PORTABLE=<buildroot-portable-id>
Environment=OVOS_BUILDROOT_PAYLOAD_SCRIPT=buildroot.external/scripts/layer3-stage-payload.py
Environment=OVOS_BUILDROOT_PAYLOAD_MANIFEST=payload.json
```

All three entries are required together. The payload manifest path is relative
to the image directory and must resolve inside that directory. The image ID and
version continue to come from the Mkosi image definition, not from the
manifest.

## Payload manifest, version 1

The manifest is JSON with the following fields:

- `schema`: `ovos-layer3-payload`.
- `version`: integer `1`.
- `packages`: non-empty array of Buildroot package names. Each package stages
  its PPD-owned target files. `record` may be `required` or `optional` (the
  default). Required means at least one Python `.dist-info/RECORD` must be
  found. Any discovered RECORD is rebuilt and validated. Exclusions are
  optional `fnmatch` patterns matched against the package's normalized
  repository-root-relative `/usr` paths.
- `files`: optional array of `{ "source", "destination" }` pairs.
  Sources are relative to the repository root; destinations are normalized
  paths below `usr/`.
- `extension_release`: optional `{ "template" }` object. Its template path is
  relative to the repository root. The stager publishes it as
  `usr/lib/extension-release.d/extension-release.<ImageId>_<ImageVersion>`.

The manifest is an allowlist: Buildroot dependency closure is not copied
implicitly. A package's ownership list remains the authority for which files
that package may contribute. If a Python RECORD references a path not owned by
that package, staging fails rather than silently assigning the file to a
different package.

The Buildroot output and OverlayFS workspace remain keyed by the Buildroot
portable ID. The final payload is kept separately at:

```text
<OUTPUT_ROOT>/portables/_payloads/<ImageId>/rootfs
```

This keeps Buildroot portable identity, Mkosi image identity, and image version
independent. Layer 3 payloads remain `/usr`-only deltas over the shared Layer 2
Runtime.
