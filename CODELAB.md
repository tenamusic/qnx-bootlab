# Build and audit your first QNX 8.0 OS image

*A hands-on codelab for the QNX Global Hackathon. Every command below
was re-run and verified on 2026-12-12 against this qnx-bootlab tree.*

## What you will learn

1. What a QNX OS image buildfile (`.build`) is, and the three parts every
   minimal image needs: a startup program, the `procnto` kernel, and a
   startup script.
2. Why buildfile mistakes are expensive: `mkifs` will happily build an
   image that boots to a dead board.
3. How to statically audit a buildfile with **qnx-bootlab** before you
   flash it — break an image on purpose, read the findings, fix it, and
   get a clean GO verdict.

**Time:** ~20 minutes. **You need:** Python 3 (standard library only, no
`pip install`), and the qnx-bootlab source tree. The QNX SDP is *not*
required for the audit steps; it is only needed if you want to build the
image with `mkifs` or compile the on-target `bootinfo` companion at the
end.

## Step 1 — Read a minimal buildfile

Here is the smallest useful QNX 8.0 image buildfile (x86_64, multiboot),
the same smoke fixture qnx-bootlab ships in `tests/fixtures/smoke.build`:

```text
[virtual=x86_64,multiboot] boot = {
    startup-x86 -D 8250
    procnto-smp-instr
}
[+script] init = {
    display_msg "qnx-bootlab mkifs smoke OK"
}
```

Three things to notice:

- The `[virtual=...] boot = { ... }` block is the **bootstrap**: the
  startup program runs first, and the kernel (`procnto-smp-instr`, the
  SMP instrumented variant) must be **last** in the block.
- `[+script] init = { ... }` is the **startup script** the kernel runs
  after boot. Here it only prints a message with `display_msg`.
- Everything else in a real image — drivers, libraries, applications —
  is added as more entries with target paths and permissions.

## Step 2 — Audit the clean image

From the qnx-bootlab directory:

```bash
PYTHONPATH=src python -m qnx_bootlab.cli tests/fixtures/smoke.build
```

(On Windows: `set PYTHONPATH=src && python -m qnx_bootlab.cli tests\fixtures\smoke.build`.
Without `PYTHONPATH=src` you will get `ModuleNotFoundError: No module
named 'qnx_bootlab'` — the package is not installed, it runs from source.)

Expected output (verified 2026-12-12):

```text
tests/fixtures/smoke.build: 2 image entries, 79 B known size; 0 error(s), 0 warning(s), 0 info — GO — no findings
```

Exit code **0**. The verdict scale is `GO` (0) / warnings only (1) /
`NO-GO` (2), so the audit drops straight into CI.

## Step 3 — Break it on purpose

Real images fail in boring ways. qnx-bootlab ships a deliberately broken
fixture, `tests/fixtures/broken.build`, with the classic mistakes planted:
the kernel is not last in the bootstrap, a plain non-SMP `procnto` on an
x86_64 target, a script with no execute bit, a setuid file that is
world-writable, host files that do not exist, a `devb-*` block driver
without its runtime library, and a startup script that runs binaries
which are not in the image.

```bash
PYTHONPATH=src python -m qnx_bootlab.cli tests/fixtures/broken.build --out report.html
```

Expected output (verified 2026-12-12, abridged):

```text
tests/fixtures/broken.build: 7 image entries, 125 B known size; 6 error(s), 5 warning(s), 1 info — NO-GO — errors found
  [ERROR] BOOT-002: procnto (procnto) is not the last item in the bootstrap block; the kernel must be last.
  [WARNING] PERM-001: /bin/broken-script: explicit perms 0o666 carry no execute bit, but the file sits where executables live.
  [ERROR] PERM-002: /sbin/setuid-tool: setuid/setgid file with perms 0o4777 is group- or world-writable.
  [WARNING] DEV-001: Block driver(s) present (devb-ahci) but libcam.so is not in the image; devb-* drivers need the CAM library at runtime unless statically linked.
  [WARNING] SCRIPT-001: Startup script runs 'io-pkt-v4-hc' but no file with that name is in the image.
report written to report.html
```

Exit code **2**. Open `report.html`: a single self-contained page with
the verdict banner, the image manifest and size breakdown, and every
finding with its rule ID, the official QNX documentation it is grounded
in, and a concrete fix. That citation rule is the project's core
discipline — a rule that cannot cite a QNX doc page does not ship.

## Step 4 — Fix it and get GO

Work through the findings the way you would on a real project:

1. Move `procnto` to the end of the bootstrap block, and pick the SMP
   variant (`procnto-smp-instr`) for a multicore x86_64 target.
2. Give executables an execute bit (`[perms=0755]`), and never ship a
   setuid file that is group- or world-writable.
3. Make sure every referenced host file actually exists where
   `[search=...]` says it does.
4. Add the runtime libraries your drivers need (for `devb-*`, that is
   `libcam.so`), or link them statically.
5. Only run commands in the startup script whose binaries are in the
   image.

Re-run the audit after each fix. When the last error clears, the verdict
flips to GO and the exit code to 0 — the same broken-to-clean arc the
demo video shows.

## Step 5 — Optional: prove it on the target

If you have the QNX SDP 8.0 installed, build the image with `mkifs` and
boot it in QEMU, then compile the on-target companion and run it on the
guest:

```bash
qcc -o bootinfo src/bootinfo/bootinfo.c
```

`bootinfo` prints the booted target's kernel version, boot time, memory
and started processes, so the static report ("what *should* boot") can be
cross-checked against the live system ("what *did* boot").

## What you learned

- A QNX buildfile is a small language: bootstrap block, startup script,
  and file entries with permissions — and `mkifs` checks almost none of
  the semantics.
- The failures that cost the most time (wrong kernel placement, missing
  libraries, scripts that cannot execute) are all visible statically,
  before flashing.
- qnx-bootlab encodes nine such checks (BOOT-001–004, PERM-001–002,
  FILE-001, DEV-001, SCRIPT-001), each citing the QNX documentation it
  comes from, and reports a GO / NO-GO verdict you can gate CI on.

*Source: qnx-bootlab, QNX Global Hackathon entry (Developer Tooling &
Host Tools). Unit tests: 23/23 passing (`PYTHONPATH=src python -m
unittest discover -s tests`).*
