# qnx-bootlab — parser design note (2026-11-25)

Grounded in `../PLAN.md` section 4. All audit rules must be cited to official
QNX documentation before they ship; no invented rules.

## Pipeline

1. **Parse** a `mkifs` `.build` file: includes, file lists, per-file
   attributes (target path, permissions, code/data placement).
2. **Resolve** against the host filesystem: which referenced files exist,
   their sizes; build the complete image manifest.
3. **Audit** (v1 rule set, from PLAN.md):
   - missing/mismatched `procnto` variant for the target CPU
   - scripts or binaries lacking execute permission
   - setuid files with unsafe permissions
   - a `devb-*` block driver listed without the libraries it needs at runtime
   - files referenced but absent from the host filesystem
   - startup-script commands whose binaries are not in the image
4. **Report**: one HTML page — image contents + size breakdown, findings
   ranked by severity, each with the doc citation and the fix.

## On-target companion

`bootinfo` (C, QNX SDP): kernel version, boot time, memory, processes started
from the image. Built and run during the user's QEMU (optionally Pi 4)
verification sessions; its output is the demo's genuine on-QNX footage.

## Test fixtures

Sample buildfiles to be collected from QNX's public sample projects during
Phase 0/1 (fixtures land under `tests/fixtures/`), plus one deliberately
broken sample buildfile for the demo.

## Implementation status (2026-12-06)

Built and unit-tested (23/23 passing): `src/qnx_bootlab/parser.py`
(buildfile grammar per the mkifs reference, incl. `[virtual=...]`
comma-in-value, sticky `[search=...]` defaults, inline `name = {...}`
files, in-place includes, host-file resolution + sizes),
`audit.py` (BOOT-001–004, PERM-001–002, FILE-001, DEV-001, SCRIPT-001;
every finding carries the doc citation and a fix), `report.py`
(single HTML page, GO / GO WITH RISKS / NO-GO verdict), `cli.py`
(exit 2 errors / 1 warnings / 0 clean). Fixtures:
`tests/fixtures/smoke.build` (copy of the real mkifs smoke buildfile —
audits GO) and `tests/fixtures/broken.build` (deliberately broken —
audits NO-GO). `src/bootinfo/bootinfo.c` is a draft companion, not yet
compiled against the SDP (needs `qcc` on the user's PC).
