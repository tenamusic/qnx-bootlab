"""Parser for QNX ``mkifs`` buildfiles (``.build``).

Grammar grounded in the QNX SDP 8.0 ``mkifs`` reference
(https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkifs.html):

* ``#`` starts a comment when it is at the start of a line or preceded by a
  space; anything between it and the end of the line is ignored.
* Each line is ``[attributes] file_specification``; both parts are optional.
  An attribute-only line sets sticky defaults for the lines that follow
  (this is how ``[search=...]`` lines work in real buildfiles).
* A file specification is either a bare ``path`` (same on host and in the
  image), ``target_path=host_path``, or an inline file whose contents are
  listed in the buildfile itself, enclosed in braces::

      [virtual=x86_64,multiboot] boot = {
          startup-x86 -D 8250
          procnto-smp-instr
      }
      [+script] init = {
          display_msg "Hello"
      }

* Buildfile inclusion happens in place: an ``include`` line (or an
  ``[include=...]`` attribute) loads another buildfile at that point.

Only the host-side, statically knowable structure is modelled here. The
parser never executes anything and never needs a QNX target.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

__all__ = [
    "BuildEntry",
    "BuildFile",
    "ParseError",
    "parse_buildfile",
    "parse_buildfile_text",
]

_ATTR_RE = re.compile(r"^\s*\[(?P<attrs>[^\]]*)\]\s*(?P<rest>.*)$")
_ASSIGN_RE = re.compile(
    r"^\s*(?P<name>[A-Za-z0-9_.\-+]+)\s*=\s*\{\s*$"
)
_INCLUDE_RE = re.compile(r"^\s*include\s+(?P<path>\S+)\s*$")


@dataclass
class BuildEntry:
    """One thing that will land in the image (or a directive about it)."""

    kind: str  # "file" | "inline" | "search"
    target: str = ""
    host: str = ""
    attrs: dict = field(default_factory=dict)
    lineno: int = 0
    raw: str = ""
    # Inline-file bodies (bootstrap / script blocks), one line each.
    block_lines: list = field(default_factory=list)
    # Resolved host path after search-path resolution ("" if unresolved).
    resolved_host: str = ""
    # Host file size in bytes when the host file exists, else None.
    size: int | None = None


@dataclass
class BuildFile:
    path: str
    entries: list = field(default_factory=list)
    search_dirs: list = field(default_factory=list)

    @property
    def files(self) -> list:
        return [e for e in self.entries if e.kind in ("file", "inline")]

    @property
    def inline_files(self) -> list:
        return [e for e in self.entries if e.kind == "inline"]

    @property
    def bootstrap(self) -> BuildEntry | None:
        """The bootstrap block (the one carrying virtual/physical)."""
        for e in self.inline_files:
            if "virtual" in e.attrs or "physical" in e.attrs:
                return e
        return None

    @property
    def scripts(self) -> list:
        return [e for e in self.inline_files if e.attrs.get("script")]

    @property
    def total_known_size(self) -> int:
        return sum(e.size or 0 for e in self.entries)


class ParseError(Exception):
    pass


def _strip_comment(line: str) -> str:
    """Remove a ``#`` comment, honouring double-quoted strings."""
    out = []
    in_quote = False
    for i, ch in enumerate(line):
        if ch == '"':
            in_quote = not in_quote
            out.append(ch)
        elif ch == "#" and not in_quote and (i == 0 or line[i - 1] in " \t"):
            break
        else:
            out.append(ch)
    return "".join(out).rstrip()


def _parse_attrs(text: str) -> dict:
    """Parse ``key=value, key, +flag, -flag`` inside ``[...]``.

    The ``virtual`` / ``physical`` values themselves contain a comma
    (``virtual=x86_64,multiboot`` = CPU + bootfile), so a bare following
    part with no ``=`` is folded back into their value.
    """
    attrs: dict = {}
    parts = [p.strip() for p in text.split(",") if p.strip()]
    i = 0
    while i < len(parts):
        part = parts[i]
        if part.startswith("+"):
            attrs[part[1:]] = True
        elif part.startswith("-"):
            attrs[part[1:]] = False
        elif "=" in part:
            key, value = part.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"')
            if key in ("virtual", "physical") and i + 1 < len(parts) \
                    and "=" not in parts[i + 1] \
                    and not parts[i + 1].startswith(("+", "-")):
                value = value + "," + parts[i + 1]
                i += 1
            attrs[key] = value
        else:
            attrs[part] = True
        i += 1
    return attrs


def _split_assignment(spec: str) -> tuple[str, str] | None:
    """Split ``target=host`` on the first ``=`` outside quotes."""
    in_quote = False
    for i, ch in enumerate(spec):
        if ch == '"':
            in_quote = not in_quote
        elif ch == "=" and not in_quote:
            return spec[:i].strip(), spec[i + 1 :].strip()
    return None


def parse_buildfile_text(
    text: str, *, source_path: str = "<string>", _depth: int = 0
) -> BuildFile:
    """Parse buildfile text. ``source_path`` is used only for diagnostics."""
    if _depth > 8:
        raise ParseError("include depth exceeded (possible include cycle)")
    build = BuildFile(path=source_path)
    sticky: dict = {}
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        lineno = i + 1
        raw = lines[i]
        i += 1
        line = _strip_comment(raw)
        if not line.strip():
            continue
        m = _ATTR_RE.match(line)
        attrs: dict = {}
        rest = line.strip()
        if m:
            attrs = _parse_attrs(m.group("attrs"))
            rest = m.group("rest").strip()
        merged = {**sticky, **attrs}
        # Attribute-only line: sticky defaults for what follows.
        if not rest:
            sticky.update(attrs)
            if "search" in attrs:
                for d in str(attrs["search"]).split(":"):
                    d = d.strip()
                    if d and d not in build.search_dirs:
                        build.search_dirs.append(d)
            if "include" in attrs:
                inc = _resolve_include(str(attrs["include"]), source_path)
                sub = _read_include(inc, _depth)
                build.entries.extend(sub.entries)
                for d in sub.search_dirs:
                    if d not in build.search_dirs:
                        build.search_dirs.append(d)
            continue
        # Inline file:  name = { ... } (rest = text after [attributes])
        am = _ASSIGN_RE.match(rest)
        if am and rest.endswith("{"):
            name = am.group("name")
            block: list[str] = []
            while i < len(lines):
                inner_raw = lines[i]
                i += 1
                inner = _strip_comment(inner_raw).strip()
                if inner == "}":
                    break
                if inner:
                    block.append(inner)
            else:
                raise ParseError(
                    f"{source_path}:{lineno}: unterminated inline file "
                    f"'{name}' (missing closing brace)"
                )
            build.entries.append(
                BuildEntry(
                    kind="inline",
                    target=name,
                    attrs=merged,
                    lineno=lineno,
                    raw=raw.strip(),
                    block_lines=block,
                    size=sum(len(b) + 1 for b in block),
                )
            )
            continue
        # include <file>
        im = _INCLUDE_RE.match(line)
        if im and not attrs:
            inc = _resolve_include(im.group("path"), source_path)
            sub = _read_include(inc, _depth)
            build.entries.extend(sub.entries)
            for d in sub.search_dirs:
                if d not in build.search_dirs:
                    build.search_dirs.append(d)
            continue
        # Plain file specification.
        split = _split_assignment(rest)
        if split:
            target, host = split
        else:
            target = host = rest
        # A bare token that is only an assignment of environment variables
        # (e.g. PATH=... inside a bootstrap block) is handled by the
        # inline-file branch above; at top level it is a file entry.
        build.entries.append(
            BuildEntry(
                kind="file",
                target=target,
                host=host,
                attrs=merged,
                lineno=lineno,
                raw=raw.strip(),
            )
        )
    return build


def _resolve_include(path: str, source_path: str) -> str:
    if os.path.isabs(path):
        return path
    base = os.path.dirname(os.path.abspath(source_path))
    return os.path.join(base, path)


def _read_include(path: str, depth: int) -> BuildFile:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError as exc:
        raise ParseError(f"cannot include buildfile '{path}': {exc}") from exc
    return parse_buildfile_text(text, source_path=path, _depth=depth + 1)


def parse_buildfile(path: str) -> BuildFile:
    """Parse a buildfile from disk and resolve host files against it."""
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    build = parse_buildfile_text(text, source_path=path)
    resolve_host_files(build)
    return build


def resolve_host_files(build: BuildFile, rootdir: str | None = None) -> None:
    """Fill in ``resolved_host`` / ``size`` for file entries.

    Resolution order for a bare host name: the ``[search=...]`` directories
    (relative to the buildfile's directory, then to ``rootdir``), then the
    buildfile's own directory. An explicit host path (contains a separator
    or is absolute) is resolved against ``rootdir`` / the buildfile dir.
    Inline files have no host file; their size is the body size.
    """
    base = os.path.dirname(os.path.abspath(build.path))
    roots = [base]
    if rootdir:
        roots.append(os.path.abspath(rootdir))
    for entry in build.entries:
        if entry.kind != "file":
            continue
        host = entry.host
        candidates: list[str] = []
        if os.path.isabs(host):
            candidates.append(host)
        elif "/" in host or "\\" in host:
            for r in roots:
                candidates.append(os.path.join(r, host))
        else:
            for d in build.search_dirs:
                if os.path.isabs(d):
                    candidates.append(os.path.join(d, host))
                else:
                    for r in roots:
                        candidates.append(os.path.join(r, d, host))
            for r in roots:
                candidates.append(os.path.join(r, host))
        for cand in candidates:
            if os.path.isfile(cand):
                entry.resolved_host = os.path.abspath(cand)
                try:
                    entry.size = os.path.getsize(cand)
                except OSError:
                    entry.size = None
                break
