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
against the live system (QEMU or Raspberry Pi 4).

## Status (2026-12-06)

Core tool implemented (Phase 1 + Phase 2 audit rules, ahead of the
Dec 5–9 window): `src/qnx_bootlab/` parses mkifs buildfiles, resolves
the image manifest, runs 9 audit rules (BOOT-001–004, PERM-001–002,
FILE-001, DEV-001, SCRIPT-001 — see `DESIGN.md`), and emits a single
HTML report. Unit tests: 23/23 passing
(`python -m unittest discover -s tests -v`); the real `mkifs-smoke`
buildfile audits clean (GO, exit 0) and the deliberately broken fixture
audits NO-GO (6 errors, 5 warnings, 1 info, exit 2).

Still to verify on the user's PC (needs the SDP): `bootinfo` C companion
(`src/bootinfo/bootinfo.c`, draft — not yet compiled with qcc), running
the tool against a real sample buildfile, and the end-to-end demo
(break → flag → fix → clean report → bootinfo output from QEMU).
Verification requires the user's myQNX free non-commercial SDP 8.0 license
and install on their Windows PC.

## Entry

**QNX Global Hackathon** (Devpost), category *Developer Tooling & Host
Tools*. Submission deadline: **Dec 16, 2026, 04:00 JST** (submit by Dec 15 JST).
