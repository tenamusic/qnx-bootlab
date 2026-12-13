"""qnx-bootlab: QNX 8.0 OS image buildfile auditor (host tool).

Parses the ``.build`` files consumed by ``mkifs``, resolves the complete
image manifest, statically audits the buildfile for mistakes that otherwise
surface only as a dead board at boot time, and emits a single HTML report.

See ``DESIGN.md`` for the pipeline and rule list, and ``../PLAN.md`` for
the hackathon plan. QNX Global Hackathon 2026, Developer Tooling & Host
Tools.
"""

__version__ = "0.1.0"
