# qnx-bootlab

A host-side auditor for QNX 8.0 OS image buildfiles: *"Will this image boot,
and what's inside it?"* — answered in one HTML report, before you flash it.

`qnx-bootlab` parses the `.build` files consumed by `mkifs`, resolves the
complete image manifest (every file, its target path, permissions and size
contribution), and statically audits the buildfile for mistakes that
otherwise surface only as a dead board at boot time. Each audit rule cites
the official QNX documentation it is grounded in.

An on-target companion (`bootinfo`, C, built with the QNX SDP) prints the
booted target's startup/system facts so a report can be cross-checked
against the live system.

**Demo video (72 s):** https://youtu.be/7oYlUdiZdP8 — broken buildfile
audits NO-GO, the fixed image audits clean, and `bootinfo` runs on a live
QNX 8.0 target in QEMU.

## Run it (host tool)

Requirements: Python 3 (standard library only, no third-party packages).
Runs on Windows, macOS and Linux; no QNX SDP is needed for the auditor
itself.

```sh
# audit a buildfile (exit 0 = GO, 1 = GO WITH RISKS, 2 = NO-GO)
PYTHONPATH=src python -m qnx_bootlab.cli path/to/image.build --out report.html

# try the bundled fixtures
PYTHONPATH=src python -m qnx_bootlab.cli tests/fixtures/smoke.build    # GO, exit 0
PYTHONPATH=src python -m qnx_bootlab.cli tests/fixtures/broken.build   # NO-GO, exit 2

# unit tests (23 tests)
PYTHONPATH=src python -m unittest discover -s tests -v
```

On Windows cmd, replace `PYTHONPATH=src` with `set PYTHONPATH=src &&`.

## Build the on-target companion (`bootinfo`)

- **QNX version:** QNX SDP 8.0 (QNX Everywhere free non-commercial license)
- **Target:** QEMU x86_64 (Quick Start Target Image); Raspberry Pi 4 also works
- **Toolchain:** `qcc` from the SDP (GCC 12 based)

```bat
:: after running qnxsdp-env.bat from your SDP install
qcc -o bootinfo src\bootinfo\bootinfo.c
```

Copy `bootinfo` onto the booted target (or bake it into the image) and run
it there; it prints the kernel version, boot time, memory and the processes
started from the image.

## Status (2026-12-14)

- Auditor complete: `src/qnx_bootlab/` parses mkifs buildfiles, resolves
  the image manifest, runs 9 audit rules (BOOT-001–004, PERM-001–002,
  FILE-001, DEV-001, SCRIPT-001 — see `DESIGN.md`), and emits a single
  self-contained HTML report.
- Unit tests: 23/23 passing. The real `mkifs-smoke` buildfile audits clean
  (GO, exit 0); the deliberately broken fixture audits NO-GO
  (6 errors, 5 warnings, 1 info, exit 2).
- Verified end to end on 2026-12-14: `bootinfo` compiled with `qcc`
  (SDP 8.0) and run on a QNX 8.0 target booted in QEMU x86_64, as shown in
  the demo video above.

## Entry

**QNX Global Hackathon** (Devpost), category *Developer Tooling & Host
Tools*. Submission deadline: **Dec 16, 2026, 04:00 JST**.
Step-by-step walkthrough: [`CODELAB.md`](CODELAB.md).
