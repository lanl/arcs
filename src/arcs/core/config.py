"""Typed payloads exchanged between the orchestrator, workflows, and clients.

These models are the wire format. They are validated by Pydantic and
serialised by the FastAPI server into the JSON envelope the React frontend
already understands, so renaming a field here is a breaking change for the
HTTP API.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

# Routes available on :class:`~arcs.core.orchestrator.ARCs`. Add a route by
# implementing it in :mod:`arcs.core.routes` and registering it in the
# orchestrator's ``routes`` dict.
SystemRoute = Literal["small", "medium", "large"]

# Event-envelope tags consumed by the frontend and CLI.
MessageType = Literal[
    "MESSAGE",
    "THINKING",
    "USER_INPUT_REQUEST",
    "CHANGE",
    "PROCESS_COMPLETE",
]


class Config(BaseModel):
    """The single config object that drives a run.

    The frontend POSTs this to ``/api/start`` and the CLI builds it from
    flags. Everything the orchestrator needs to know about a run lives
    here; nothing else is implicit.
    """

    library: str = Field(default="default-library", description="Logical library name (currently informational).")
    collection: str = Field(..., description="Vector-store collection / on-disk library directory.")
    user_timeout: int = Field(default=10000, alias="userTimeout", description="Milliseconds to wait for user feedback.")
    reiterations: int = Field(default=3, ge=0, description="Maximum number of refinement loops per stage.")
    system: SystemRoute = Field(default="medium", description="Which workflow to run.")
    toggled: list[bool] = Field(
        default_factory=lambda: [False, False, False],
        description="Per-stage flags enabling user-feedback prompts.",
    )
    start_message: str = Field(..., alias="startMessage", description="The user query / task description.")
    reqs: str = Field(default="", description="Optional path to an extra requirements.txt for the run venv.")
    save: bool = Field(default=False, description="Persist the full run history to ``ARCS_OUTPUTS_DIR``.")

    model_config = {"populate_by_name": True}


class Message(BaseModel):
    """A single status / result event published by a workflow."""

    id: int = Field(..., description="Stage identifier: 0 breakdown, 1 code, 2 test, etc.")
    input: str = Field(..., description="Human-readable text payload.")
    history: list = Field(default_factory=list, description="Per-stage history trace.")
    iterations: int = 0
    time: int = 0
    tokens_generated: int = 0
    artifacts: list[dict] | None = None


class SocketMessage(BaseModel):
    """The websocket envelope wrapping every outbound :class:`Message`."""

    type: MessageType = "MESSAGE"
    payload: Message | dict
    timestamp: int = 0
