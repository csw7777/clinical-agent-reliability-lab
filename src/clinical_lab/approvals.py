"""Explicit human-approval records for write operations.

W08 requires that writes pass through a human approval step. This module
records who approved a write, when, and against which idempotency key, so the
approval is auditable and replayable. All data is synthetic.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone

APPROVAL_SCHEMA = """
CREATE TABLE IF NOT EXISTS approvals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor TEXT NOT NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    decision TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


@dataclass(frozen=True)
class Approval:
    """One recorded approval decision."""

    actor: str
    idempotency_key: str
    decision: str
    reason: str
    created_at: str


class ApprovalStore:
    """Persistent store of approval decisions keyed by idempotency key."""

    def __init__(self, path: str) -> None:
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(APPROVAL_SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        try:
            yield self._conn
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise

    def record(
        self, actor: str, idempotency_key: str, decision: str, reason: str
    ) -> Approval:
        created_at = datetime.now(timezone.utc).isoformat()
        with self.transaction() as conn:
            conn.execute(
                "INSERT INTO approvals (actor, idempotency_key, decision, "
                "reason, created_at) VALUES (?, ?, ?, ?, ?)",
                (actor, idempotency_key, decision, reason, created_at),
            )
        return Approval(
            actor=actor,
            idempotency_key=idempotency_key,
            decision=decision,
            reason=reason,
            created_at=created_at,
        )

    def get(self, idempotency_key: str) -> Approval | None:
        row = self._conn.execute(
            "SELECT * FROM approvals WHERE idempotency_key = ?",
            (idempotency_key,),
        ).fetchone()
        if row is None:
            return None
        return Approval(
            actor=row["actor"],
            idempotency_key=row["idempotency_key"],
            decision=row["decision"],
            reason=row["reason"],
            created_at=row["created_at"],
        )

    def list(self, limit: int = 100) -> list[Approval]:
        rows = self._conn.execute(
            "SELECT * FROM approvals ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [
            Approval(
                actor=r["actor"],
                idempotency_key=r["idempotency_key"],
                decision=r["decision"],
                reason=r["reason"],
                created_at=r["created_at"],
            )
            for r in rows
        ]
