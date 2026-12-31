"""Synthetic care-coordination guideline corpus for retrieval evaluation.

Every guideline is fictional and written for engineering evaluation only.
Nothing here is real medical guidance.
"""

from __future__ import annotations

from .models import CarePlan

SYNTHETIC_GUIDELINES: list[CarePlan] = [
    CarePlan(
        id="cp-000001",
        title="Diabetes follow-up cadence",
        source="Synthetic Care Coordination Handbook, section 2.1",
        body=(
            "Synthetic care-coordination guidance: patients with elevated "
            "HbA1c should have a follow-up visit within 90 days and repeat "
            "laboratory testing at the next visit. Scheduling is coordinated "
            "by the care team; no autonomous clinical decisions are made."
        ),
    ),
    CarePlan(
        id="cp-000002",
        title="Anemia recheck window",
        source="Synthetic Care Coordination Handbook, section 3.4",
        body=(
            "Synthetic guidance: low hemoglobin results should be rechecked "
            "within 30 days as part of routine care coordination. The recheck "
            "is scheduled through the standard follow-up workflow."
        ),
    ),
    CarePlan(
        id="cp-000003",
        title="Renal function monitoring",
        source="Synthetic Care Coordination Handbook, section 4.2",
        body=(
            "Synthetic guidance: creatinine trends are reviewed at each "
            "scheduled follow-up. No autonomous medication changes are made by "
            "the coordination workflow; escalation follows the care team's "
            "review process."
        ),
    ),
    CarePlan(
        id="cp-000004",
        title="Post-visit lab ordering window",
        source="Synthetic Care Coordination Handbook, section 5.1",
        body=(
            "Synthetic guidance: routine laboratory panels ordered after a "
            "visit should be completed within 14 days. Pending orders are "
            "tracked in the coordination queue until results are finalized."
        ),
    ),
    CarePlan(
        id="cp-000005",
        title="Missed appointment recovery",
        source="Synthetic Care Coordination Handbook, section 6.3",
        body=(
            "Synthetic guidance: a missed follow-up appointment triggers an "
            "outreach task within 3 business days. If the patient cannot be "
            "reached, the encounter is flagged for care-team review rather "
            "than automatically rescheduled."
        ),
    ),
    CarePlan(
        id="cp-000006",
        title="Glucose monitoring cadence",
        source="Synthetic Care Coordination Handbook, section 2.4",
        body=(
            "Synthetic guidance: patients on glucose-lowering therapy have "
            "fasting glucose checked at each quarterly coordination review. "
            "Results outside the synthetic reference range are queued for "
            "care-team review, not acted on automatically."
        ),
    ),
    CarePlan(
        id="cp-000007",
        title="Documentation completeness check",
        source="Synthetic Care Coordination Handbook, section 7.2",
        body=(
            "Synthetic guidance: every closed encounter must record the "
            "follow-up plan, ordered laboratory tests, and any pending "
            "outreach tasks. Incomplete encounters are returned to the "
            "coordinating nurse for completion."
        ),
    ),
    CarePlan(
        id="cp-000008",
        title="Referral tracking",
        source="Synthetic Care Coordination Handbook, section 8.1",
        body=(
            "Synthetic guidance: outbound referrals are tracked until a "
            "receiving appointment is booked or the referral is closed. "
            "Referrals pending longer than 60 days appear on the weekly "
            "coordination review list."
        ),
    ),
]


def load_guidelines() -> list[CarePlan]:
    """Return the full synthetic guideline corpus."""
    return list(SYNTHETIC_GUIDELINES)
