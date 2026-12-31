"""Approval record tests for the W08 human-approval gate."""

from __future__ import annotations

import pytest

from clinical_lab.approvals import ApprovalStore


@pytest.fixture()
def approvals(tmp_path) -> ApprovalStore:
    return ApprovalStore(tmp_path / "approvals.db")


def test_record_and_retrieve(approvals):
    approval = approvals.record(
        "dr-review", "key-00000001", "approved", "clinically appropriate"
    )
    assert approval.decision == "approved"
    fetched = approvals.get("key-00000001")
    assert fetched is not None
    assert fetched.actor == "dr-review"
    assert fetched.reason == "clinically appropriate"


def test_missing_key_returns_none(approvals):
    assert approvals.get("nope") is None


def test_decision_denied_recorded(approvals):
    approvals.record("dr-review", "key-00000002", "denied", "out of scope")
    fetched = approvals.get("key-00000002")
    assert fetched is not None
    assert fetched.decision == "denied"


def test_list_returns_recent_first(approvals):
    approvals.record("a", "key-00000003", "approved", "r1")
    approvals.record("b", "key-00000004", "approved", "r2")
    listed = approvals.list()
    assert [item.idempotency_key for item in listed] == [
        "key-00000004",
        "key-00000003",
    ]


def test_duplicate_idempotency_key_rejected(approvals):
    from sqlite3 import IntegrityError

    approvals.record("a", "key-00000005", "approved", "r1")
    with pytest.raises(IntegrityError):
        approvals.record("b", "key-00000005", "approved", "r2")
