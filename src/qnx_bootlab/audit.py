"""Static audit rules for QNX ``mkifs`` buildfiles.

Every rule is grounded in the official QNX SDP 8.0 documentation; each
finding carries the doc it is grounded in so a user can check the claim
instead of taking the tool's word for it.

Doc references used here
------------------------
* ``mkifs`` — QNX SDP 8.0 Utilities Reference,
  https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html
* ``Building Embedded Systems`` (bootstrap file, startup, procnto) —
  QNX SDP 8.0, https://www.qnx.com/developers/docs/8.0/
* ``devb-*`` block drivers and ``libcam.so`` — QNX SDP 8.0 Utilities
  Reference (devb-* entries document the CAM library dependency).

Severities: ``error`` (image very likely will not boot / is broken),
``warning`` (probably wrong, verify before shipping),
``info`` (could not be verified on this host — needs the SDP/QNX target).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from .parser import BuildEntry, BuildFile

__all__ = ["Finding", "audit"]

MKIFS_DOC = (
    "mkifs — QNX SDP 8.0 Utilities Reference "
    "(qnx.com/developers/docs/8.0, com.qnx.doc.neutrino.utilities, mkifs)"
)
BUILDING_DOC = (
    "Building Embedded Systems — QNX SDP 8.0 (bootstrap file, startup, "
    "procnto; qnx.com/developers/docs/8.0)"
)
DEVB_DOC = (
    "devb-* — QNX SDP 8.0 Utilities Reference "
    "(block drivers; libcam.so CAM library dependency)"
)

# Commands the startup script understands itself (not files in the image).
# ``display_msg`` / ``waitfor`` / ``reopen`` are interpreted by the startup
# program; the rest are the usual script helpers documented alongside the
# sample buildfiles in Building Embedded Systems.
SCRIPT_BUILTINS = {
    "display_msg",
    "waitfor",
    "reopen",
    "sched_aps",
    "on",
    "mount",
    "umount",
    "ln",
    "cp",
    "mv",
    "rm",
    "mkdir",
    "echo",
    "sleep",
    "seedres",
    "setconf",
    "getconf",
    "use",
    "pidin",
    "sin",
    "ksh",
    "sh",
}

# Directories whose contents are expected to be executable.
EXEC_DIRS = ("/bin/", "/sbin/", "/usr/bin/", "/usr/sbin/", "/proc/boot")


@dataclass
class Finding:
    rule: str
    severity: str  # "error" | "warning" | "info"
    message: str
    fix: str
    doc: str
    lineno: int = 0
    entry: str = ""


def audit(build: BuildFile) -> list:
    findings: list[Finding] = []
    findings.extend(_audit_bootstrap(build))
    findings.extend(_audit_permissions(build))
    findings.extend(_audit_files_present(build))
    findings.extend(_audit_devb(build))
    findings.extend(_audit_script(build))
    return findings


def _bootstrap_lines(build: BuildFile) -> list:
    boot = build.bootstrap
    return boot.block_lines if boot else []


def _audit_bootstrap(build: BuildFile) -> list:
    out: list[Finding] = []
    boot = build.bootstrap
    if boot is None:
        out.append(
            Finding(
                rule="BOOT-001",
                severity="error",
                message="No bootstrap block found: no inline file carries "
                "a [virtual=...] or [physical=...] attribute.",
                fix="Add a bootstrap block, e.g. "
                "[virtual=x86_64,multiboot] boot = { startup-x86 "
                "procnto-smp-instr }.",
                doc=MKIFS_DOC + "; " + BUILDING_DOC,
            )
        )
        return out
    lines = [ln for ln in boot.block_lines]
    # First token of each line, skipping VAR=value assignments.
    tokens = []
    for ln in lines:
        parts = ln.split()
        if not parts:
            continue
        first = parts[0]
        if "=" in first and not first.startswith("/"):
            continue
        tokens.append((first, ln))
    kernels = [(t, ln) for t, ln in tokens if t.startswith("procnto")]
    startups = [(t, ln) for t, ln in tokens if t.startswith("startup-")]
    if not kernels:
        out.append(
            Finding(
                rule="BOOT-001",
                severity="error",
                message="Bootstrap block has no procnto kernel: the image "
                "has no kernel to hand control to after startup.",
                fix="Add the matching procnto variant as the last line of "
                "the bootstrap block (e.g. procnto-smp-instr).",
                doc=BUILDING_DOC,
                lineno=boot.lineno,
                entry=boot.target,
            )
        )
    if not startups:
        out.append(
            Finding(
                rule="BOOT-004",
                severity="warning",
                message="Bootstrap block has no startup-* program: nothing "
                "receives control from the boot loader first.",
                fix="Add the startup for the target first in the bootstrap "
                "block (e.g. startup-x86 for x86_64, "
                "startup-bcm2711-rpi4 for Raspberry Pi 4).",
                doc=BUILDING_DOC,
                lineno=boot.lineno,
                entry=boot.target,
            )
        )
    if kernels and tokens and tokens[-1][0] != kernels[-1][0]:
        out.append(
            Finding(
                rule="BOOT-002",
                severity="error",
                message=f"procnto ({kernels[-1][0]}) is not the last item "
                "in the bootstrap block; the kernel must be last.",
                fix="Move the procnto line to the end of the bootstrap "
                "block.",
                doc=BUILDING_DOC,
                lineno=boot.lineno,
                entry=boot.target,
            )
        )
    cpu = str(boot.attrs.get("virtual", "")).split(",")[0].strip()
    if kernels:
        kernel = kernels[-1][0]
        if cpu in ("x86_64", "x86") and kernel == "procnto":
            out.append(
                Finding(
                    rule="BOOT-003",
                    severity="warning",
                    message="Plain procnto on an x86_64 target: the "
                    "non-SMP, non-instrumented kernel is an unusual pick "
                    "for a multicore target.",
                    fix="Verify the choice; the usual x86_64 pick is "
                    "procnto-smp-instr (SMP + instrumented).",
                    doc=BUILDING_DOC,
                    lineno=boot.lineno,
                    entry=boot.target,
                )
            )
        if cpu.startswith("aarch64") and kernel.startswith("procnto") \
                and "smp" not in kernel:
            out.append(
                Finding(
                    rule="BOOT-003",
                    severity="warning",
                    message=f"{kernel} on an aarch64 target: the Pi 4 / "
                    "aarch64 sample buildfiles use procnto-smp-instr.",
                    fix="Verify the choice; the usual aarch64 pick is "
                    "procnto-smp-instr.",
                    doc=BUILDING_DOC,
                    lineno=boot.lineno,
                    entry=boot.target,
                )
            )
    return out


def _perms_value(attrs: dict) -> int | None:
    raw = attrs.get("perms")
    if raw is None:
        return None
    try:
        return int(str(raw), 8)
    except ValueError:
        return None


def _audit_permissions(build: BuildFile) -> list:
    out: list[Finding] = []
    for e in build.files:
        perms = _perms_value(e.attrs)
        if perms is None:
            continue
        # Setuid/setgid combined with group/other write: unsafe.
        if perms & 0o6000 and perms & 0o022:
            out.append(
                Finding(
                    rule="PERM-002",
                    severity="error",
                    message=f"{e.target}: setuid/setgid file with "
                    f"perms {oct(perms)} is group- or world-writable.",
                    fix="Remove the write bits (e.g. perms=4755) or drop "
                    "the setuid/setgid bit.",
                    doc=MKIFS_DOC + " (perms attribute)",
                    lineno=e.lineno,
                    entry=e.target,
                )
            )
        # Executable location without any execute bit.
        norm = "/" + e.target.lstrip("/")
        in_exec_dir = any(
            norm.startswith(d) or norm == d.rstrip("/")
            for d in EXEC_DIRS
        )
        if in_exec_dir and not (perms & 0o111):
            out.append(
                Finding(
                    rule="PERM-001",
                    severity="warning",
                    message=f"{e.target}: explicit perms {oct(perms)} "
                    "carry no execute bit, but the file sits where "
                    "executables live.",
                    fix="Add the execute bit (e.g. perms=0755) or move "
                    "the file out of the executable directory.",
                    doc=MKIFS_DOC + " (perms attribute)",
                    lineno=e.lineno,
                    entry=e.target,
                )
            )
    return out


def _audit_files_present(build: BuildFile) -> list:
    out: list[Finding] = []
    base = os.path.dirname(os.path.abspath(build.path))
    search_dirs_exist = any(
        os.path.isdir(d) or os.path.isdir(os.path.join(base, d))
        for d in build.search_dirs
    )
    for e in build.entries:
        if e.kind != "file":
            continue
        if e.resolved_host:
            continue
        explicit = "/" in e.host or "\\" in e.host or os.path.isabs(e.host)
        if explicit:
            out.append(
                Finding(
                    rule="FILE-001",
                    severity="error",
                    message=f"{e.target}: host file '{e.host}' not found "
                    "(checked relative to the buildfile directory).",
                    fix="Fix the host path, or add the file to the host "
                    "before running mkifs.",
                    doc=MKIFS_DOC + " (file_specification)",
                    lineno=e.lineno,
                    entry=e.target,
                )
            )
        elif build.search_dirs and search_dirs_exist:
            out.append(
                Finding(
                    rule="FILE-001",
                    severity="error",
                    message=f"{e.target}: '{e.host}' not found in any "
                    "[search=...] directory on this host.",
                    fix="Add the file to a search directory, or fix the "
                    "name / search path.",
                    doc=MKIFS_DOC + " (search attribute)",
                    lineno=e.lineno,
                    entry=e.target,
                )
            )
        elif build.search_dirs:
            out.append(
                Finding(
                    rule="FILE-001",
                    severity="info",
                    message=f"{e.target}: '{e.host}' could not be "
                    "verified on this host — none of the [search=...] "
                    "directories exist here (no SDP install on this "
                    "machine).",
                    fix="Re-run on the host with the QNX SDP installed, "
                    "or point [search=...] at the SDP target directories.",
                    doc=MKIFS_DOC + " (search attribute)",
                    lineno=e.lineno,
                    entry=e.target,
                )
            )
    return out


def _audit_devb(build: BuildFile) -> list:
    out: list[Finding] = []
    targets = {e.target for e in build.files}
    basenames = {os.path.basename(t) for t in targets}
    drivers = sorted(b for b in basenames if b.startswith("devb-"))
    if drivers and "libcam.so" not in basenames:
        out.append(
            Finding(
                rule="DEV-001",
                severity="warning",
                message="Block driver(s) present (" + ", ".join(drivers) +
                ") but libcam.so is not in the image; devb-* drivers "
                "need the CAM library at runtime unless statically "
                "linked.",
                fix="Add libcam.so to the image, or verify the driver is "
                "statically linked against it.",
                doc=DEVB_DOC,
            )
        )
    return out


def _audit_script(build: BuildFile) -> list:
    out: list[Finding] = []
    basenames = {
        os.path.basename(e.target) for e in build.files
    } | {
        # Bootstrap-block programs are in the image too (they are the
        # first thing the target runs). Script blocks are NOT included:
        # a script command must not count as its own binary.
        os.path.basename(ln.split()[0])
        for e in build.inline_files
        if not e.attrs.get("script")
        for ln in e.block_lines
        if ln.split() and "=" not in ln.split()[0]
    }
    for script in build.scripts:
        for ln in script.block_lines:
            parts = ln.split()
            if not parts:
                continue
            cmd = parts[0]
            if "=" in cmd and not cmd.startswith("/"):
                continue  # VAR=value assignment, not a command
            if cmd in SCRIPT_BUILTINS:
                continue
            if cmd.startswith("/"):
                base = os.path.basename(cmd)
                if base not in basenames:
                    out.append(
                        Finding(
                            rule="SCRIPT-001",
                            severity="warning",
                            message=f"Startup script runs '{cmd}' but no "
                            "file with that name is in the image.",
                            fix="Add the binary to the image, or fix the "
                            "command name / path.",
                            doc=BUILDING_DOC,
                            lineno=script.lineno,
                            entry=script.target,
                        )
                    )
            elif cmd not in basenames:
                out.append(
                    Finding(
                        rule="SCRIPT-001",
                        severity="warning",
                        message=f"Startup script runs '{cmd}' but no "
                        "file with that name is in the image.",
                        fix="Add the binary to the image, or fix the "
                        "command name.",
                        doc=BUILDING_DOC,
                        lineno=script.lineno,
                        entry=script.target,
                    )
                )
    return out
