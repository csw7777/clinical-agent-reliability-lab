"""Typed tools with strict validation, read/write separation, and auditing.

Every tool call is validated by Pydantic before touching the store, and
every read or write is recorded in the audit log with actor and resource
references.
"""

from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError

from .models import Appointment, AppointmentStatus, utc_now
from .store import Store


class ToolError(Exception):
    """Raised when a tool call is rejected by validation or policy."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class ToolContext(BaseModel):
    """Caller identity and permissions for one tool invocation."""

    actor: str = Field(min_length=1, max_length=64)
    role: Literal["reader", "writer", "admin"] = "reader"
    allowed_patient_ids: list[str] | None = Field(
        default=None,
        description="Restrict this actor to the listed patients. None means all.",
    )

    def may_access(self, patient_id: str) -> bool:
        if self.allowed_patient_ids is None:
            return True
        return patient_id in self.allowed_patient_ids

    def may_write(self) -> bool:
        return self.role in ("writer", "admin")


class GetPatientInput(BaseModel):
    patient_id: str = Field(pattern=r"^pat-[0-9]{6}$")


class ListObservationsInput(BaseModel):
    patient_id: str = Field(pattern=r"^pat-[0-9]{6}$")
    limit: int = Field(default=20, ge=1, le=100)


class GetGuidelineInput(BaseModel):
    guideline_id: str = Field(pattern=r"^cp-[0-9]{6}$")


class ScheduleAppointmentInput(BaseModel):
    patient_id: str = Field(pattern=r"^pat-[0-9]{6}$")
    starts_at: str = Field(description="ISO-8601 timestamp, timezone required.")
    reason: str = Field(min_length=3, max_length=200)
    idempotency_key: str = Field(min_length=8, max_length=64)


class Tool:
    """Base class enforcing validation, access control, and auditing."""

    name: str = "tool"
    write: bool = False

    def __init__(self, store: Store) -> None:
        self.store = store

    def _audit(self, context: ToolContext, resource_type: str, resource_id: str) -> None:
        self.store.record_audit(
            actor=context.actor,
            action=f"{self.name}:{'write' if self.write else 'read'}",
            resource_type=resource_type,
            resource_id=resource_id,
            created_at=utc_now().isoformat(),
        )

    def _check_patient_access(self, context: ToolContext, patient_id: str) -> None:
        if not context.may_access(patient_id):
            raise ToolError("forbidden", f"actor may not access patient {patient_id}")

    def run(self, context: ToolContext, payload: dict[str, Any]) -> dict[str, Any]:
        input_model = self._input_model()
        try:
            validated = input_model.model_validate(payload)
        except ValidationError as error:
            raise ToolError("invalid_input", error.errors()[0]["msg"]) from error
        if self.write and not context.may_write():
            raise ToolError("forbidden", f"actor role cannot write via {self.name}")
        return self.execute(context, validated)

    def _input_model(self) -> type[BaseModel]:
        raise NotImplementedError

    def execute(self, context: ToolContext, payload: BaseModel) -> dict[str, Any]:
        raise NotImplementedError


class GetPatient(Tool):
    name = "get_patient"

    def _input_model(self) -> type[BaseModel]:
        return GetPatientInput

    def execute(self, context: ToolContext, payload: GetPatientInput) -> dict[str, Any]:
        self._check_patient_access(context, payload.patient_id)
        patient = self.store.get_patient(payload.patient_id)
        if patient is None:
            raise ToolError("not_found", f"patient {payload.patient_id} not found")
        self._audit(context, "patient", patient.id)
        return {"patient": patient.model_dump(mode="json")}


class ListObservations(Tool):
    name = "list_observations"

    def _input_model(self) -> type[BaseModel]:
        return ListObservationsInput

    def execute(
        self, context: ToolContext, payload: ListObservationsInput
    ) -> dict[str, Any]:
        self._check_patient_access(context, payload.patient_id)
        if self.store.get_patient(payload.patient_id) is None:
            raise ToolError("not_found", f"patient {payload.patient_id} not found")
        observations = self.store.list_observations(
            payload.patient_id, limit=payload.limit
        )
        self._audit(context, "patient", payload.patient_id)
        return {
            "patient_id": payload.patient_id,
            "count": len(observations),
            "observations": [o.model_dump(mode="json") for o in observations],
        }


class GetGuideline(Tool):
    name = "get_guideline"

    def _input_model(self) -> type[BaseModel]:
        return GetGuidelineInput

    def execute(self, context: ToolContext, payload: GetGuidelineInput) -> dict[str, Any]:
        plans = {plan.id: plan for plan in self.store.list_care_plans()}
        plan = plans.get(payload.guideline_id)
        if plan is None:
            raise ToolError("not_found", f"guideline {payload.guideline_id} not found")
        self._audit(context, "care_plan", plan.id)
        return {"guideline": plan.model_dump(mode="json")}


class ScheduleAppointment(Tool):
    name = "schedule_appointment"
    write = True

    def _input_model(self) -> type[BaseModel]:
        return ScheduleAppointmentInput

    def execute(
        self, context: ToolContext, payload: ScheduleAppointmentInput
    ) -> dict[str, Any]:
        self._check_patient_access(context, payload.patient_id)
        if self.store.get_patient(payload.patient_id) is None:
            raise ToolError("not_found", f"patient {payload.patient_id} not found")

        existing = self.store.get_appointment_by_idempotency_key(
            payload.idempotency_key
        )
        if existing is not None:
            self._audit(context, "appointment", existing.id)
            return {
                "appointment": existing.model_dump(mode="json"),
                "idempotent_replay": True,
            }

        from datetime import datetime

        try:
            starts_at = datetime.fromisoformat(payload.starts_at)
        except ValueError as error:
            raise ToolError("invalid_input", "starts_at is not ISO-8601") from error
        if starts_at.tzinfo is None:
            raise ToolError("invalid_input", "starts_at must be timezone-aware")
        if starts_at <= utc_now():
            raise ToolError("invalid_input", "starts_at must be in the future")

        appointment = Appointment(
            id=f"apt-{uuid.uuid4().hex[:12]}",
            patient_id=payload.patient_id,
            status=AppointmentStatus.BOOKED,
            starts_at=starts_at,
            reason=payload.reason,
            idempotency_key=payload.idempotency_key,
        )
        try:
            self.store.add_appointment(appointment)
        except Exception:
            # A concurrent request with the same idempotency key may have won
            # the unique-constraint race. Return the stored appointment so the
            # call stays idempotent instead of surfacing a raw integrity error.
            existing = self.store.get_appointment_by_idempotency_key(
                payload.idempotency_key
            )
            if existing is not None:
                self._audit(context, "appointment", existing.id)
                return {
                    "appointment": existing.model_dump(mode="json"),
                    "idempotent_replay": True,
                }
            raise
        self._audit(context, "appointment", appointment.id)
        return {
            "appointment": appointment.model_dump(mode="json"),
            "idempotent_replay": False,
        }


READ_TOOLS: dict[str, Tool] = {
    tool.name: tool
    for tool in (GetPatient, ListObservations, GetGuideline)
}
WRITE_TOOLS: dict[str, Tool] = {
    tool.name: tool for tool in (ScheduleAppointment,)
}
ALL_TOOLS: dict[str, Tool] = {**READ_TOOLS, **WRITE_TOOLS}


def call_tool(
    name: str, store: Store, context: ToolContext, payload: dict[str, Any]
) -> dict[str, Any]:
    """Dispatch one validated tool call."""
    tool = ALL_TOOLS.get(name)
    if tool is None:
        raise ToolError("unknown_tool", f"tool {name} does not exist")
    return tool(store).run(context, payload)
