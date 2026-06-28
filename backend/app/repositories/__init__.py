"""Owner-scoped repository layer.

Repositories are the only sanctioned path to audit data. Each is constructed
with a session and the caller's ``owner_id`` (the authenticated user's id) and
filters every query by that owner (Req 2.2, 2.3). In V1.0 there is no
Row-Level Security; this application-level scoping is the sole isolation
mechanism (see ADR 0003).
"""

from __future__ import annotations

from .audit_repository import AuditRepository
from .base import OwnerScopedRepository
from .finding_repository import FindingRepository

__all__ = [
    "OwnerScopedRepository",
    "AuditRepository",
    "FindingRepository",
]
