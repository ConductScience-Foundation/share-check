"""share-check: Pre-deposit scientific dataset linter and SHARE 2.0 readiness auditor."""

from share_check.auditor import (
    AUDIT_RUBRIC_VERSION,
    AuditReport,
    SignalAudit,
    audit_directory,
    init_metadata_scaffold,
    render_markdown_report,
    render_terminal_report,
)

__version__ = "0.1.0"

__all__ = [
    "AUDIT_RUBRIC_VERSION",
    "AuditReport",
    "SignalAudit",
    "__version__",
    "audit_directory",
    "init_metadata_scaffold",
    "render_markdown_report",
    "render_terminal_report",
]
