"""The three workflow routes — ``small``, ``medium``, ``large``.

A route is an ``async`` function that consumes an :class:`~arcs.ARCs`
and publishes :class:`Message` events through ``arcs.publish``. The
orchestrator selects one route by name; routes are responsible for
populating ``arcs.result`` (a :class:`RunResult`) with the final output,
history, and artifacts.

* **small** — single-shot RAG: vector search + one LLM call.
* **medium** — breakdown + code generation. No execution.
* **large** — breakdown + code generation + test + refine.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import TYPE_CHECKING

from arcs.core.config import Message
from arcs.workflows.code_generation import CodeGeneration
from arcs.workflows.code_testing import CodeTesting
from arcs.workflows.question_breakdown import QuestionBreakdown

if TYPE_CHECKING:
    from arcs.core.orchestrator import ARCs

logger = logging.getLogger(__name__)


_PROMPT_QUESTION_REFINE = """
Your role is to implement the user feedback for the given steps.
Return the response with each step delimited by `!` characters.

Original steps:
!
{step1}
!

Updated steps reflecting the user feedback:
"""

_PROMPT_CODE_REFINE = "Your role is to implement the user feedback in the code."


async def run_small(arcs: ARCs) -> None:
    """Single-shot retrieval + LLM answer."""
    history: list[str] = []
    await arcs.publish(
        {"input": "Retrieving relevant information", "id": 1}, types="THINKING"
    )

    context_items: list = []
    try:
        results = arcs.connector.vector_search(query=arcs.query, n_results=3)
        documents = results.get("documents") or []
        if documents:
            for raw in documents[0]:
                try:
                    context_items.append(json.loads(raw))
                except (json.JSONDecodeError, TypeError):
                    context_items.append(raw)
    except Exception as exc:
        logger.error("Vector search failed in small route: %s", exc)

    history.append(json.dumps(context_items))
    context_block = json.dumps(context_items)

    base_prompt = (
        "You are an expert Python assistant.\n"
        f"Question: {arcs.query}\n"
        f"Relevant context: {context_block}\n"
        "Craft a concise answer or Python code snippet that directly addresses the "
        "question. Use the provided context when helpful. Return only the answer/code."
    )
    answer = arcs.llm.invoke(base_prompt)
    history.append(answer)

    preview = Message(
        id=1, input=answer, history=history.copy(), iterations=0,
        time=0, tokens_generated=0,
    )
    await arcs.publish(preview.model_dump(), direction="out")

    final = answer
    if arcs.is_toggle_on(0):
        prompt_msg = Message(
            id=1, input="Provide feedback for the suggested answer.",
            history=[], iterations=0, time=0, tokens_generated=0,
        )
        await arcs.publish(
            prompt_msg.model_dump(), direction="out", types="USER_INPUT_REQUEST"
        )
        await asyncio.sleep(arcs.timeout)
        user = await arcs.events.pull("in")
        if user:
            feedback = (user.get("payload") or {}).get("input", "") if isinstance(user, dict) else ""
            refined = arcs.llm.invoke(
                "You drafted the following response.\n"
                f"Question: {arcs.query}\n"
                f"Context: {context_block}\n"
                f"Current answer: {final}\n"
                f"User feedback: {feedback}\n"
                "Update the answer to incorporate the feedback. Return only the revised answer/code."
            )
            final = refined
            history.append(final)
            await arcs.publish(
                Message(
                    id=1, input=final, history=history.copy(),
                    iterations=0, time=0, tokens_generated=0,
                ).model_dump(),
                direction="out",
                types="CHANGE",
            )

    if arcs.save:
        arcs.save_run(
            {
                "query": arcs.query,
                "context": context_items,
                "history": history,
                "answer": final,
            }
        )

    arcs.result.final_output = final
    arcs.result.history = list(history)

    await arcs.publish(
        Message(
            id=1, input=final, history=history,
            iterations=0, time=0, tokens_generated=0,
        ).model_dump(),
        direction="out",
        types="PROCESS_COMPLETE",
    )


async def run_medium(arcs: ARCs) -> None:
    """Breakdown + code generation, no execution."""
    saved: dict = {}
    breakdown = QuestionBreakdown(
        arcs.reiterations, arcs.llm, arcs.connector, event_stream=arcs.events
    )
    first_state = await breakdown.start(arcs.query)
    steps = first_state["Steps"]

    await arcs.publish(
        Message(
            id=0, input=str(steps), history=first_state["History"],
            iterations=0, time=0, tokens_generated=0,
        ).model_dump(),
        direction="out",
    )

    if arcs.is_toggle_on(0):
        await _await_user_feedback(arcs, "Provide feedback on the breakdown.", id_=0)
        user = await arcs.events.pull("in")
        if user:
            response = (user.get("payload") or {}).get("input", "") if isinstance(user, dict) else ""
            refined = arcs.llm.invoke(
                f"{_PROMPT_QUESTION_REFINE}\n code:{steps}\nuser feedback : \n{response}"
            )
            steps = re.findall(r"!([^!]*)!", refined) or steps
            await arcs.publish(
                Message(
                    id=0, input=str(steps), history=[],
                    iterations=0, time=0, tokens_generated=0,
                ).model_dump(),
                direction="out",
                types="CHANGE",
            )

    if arcs.save:
        saved["breakdown"] = {"answer": steps, "history": first_state["History"]}

    generator = CodeGeneration(
        arcs.reiterations, arcs.llm, arcs.connector, event_stream=arcs.events
    )
    second_state = await generator.start(query=arcs.query, steps=steps)
    final_code = second_state["FinalCode"]

    await arcs.publish(
        Message(
            id=1, input=final_code, history=second_state["History"],
            iterations=second_state.get("Regenerate", 0) or 0,
            time=0, tokens_generated=0,
        ).model_dump(),
        direction="out",
    )

    if arcs.is_toggle_on(1):
        await _await_user_feedback(
            arcs, "Suggest edits or improvements for the generated code.", id_=1
        )
        user = await arcs.events.pull("in")
        if user:
            response = (user.get("payload") or {}).get("input", "") if isinstance(user, dict) else ""
            final_code = arcs.llm.invoke(
                f"{_PROMPT_CODE_REFINE}\n code:{final_code}\nuser feedback : \n{response}"
            )
            second_state["History"].append(final_code)
            await arcs.publish(
                Message(
                    id=1, input=final_code, history=[],
                    iterations=0, time=0, tokens_generated=0,
                ).model_dump(),
                direction="out",
                types="CHANGE",
            )

    if arcs.save:
        saved["codeGen"] = {"answer": final_code, "history": second_state["History"]}
        arcs.save_run(saved)

    arcs.result.final_output = final_code
    arcs.result.history = list(second_state["History"])
    arcs.result.iterations = second_state.get("Regenerate", 0) or 0

    await arcs.publish(
        Message(
            id=1, input=final_code, history=second_state["History"],
            iterations=arcs.result.iterations,
            time=0, tokens_generated=0,
        ).model_dump(),
        direction="out",
        types="PROCESS_COMPLETE",
    )


async def run_large(arcs: ARCs) -> None:
    """Breakdown + code generation + tested execution."""
    saved: dict = {}
    breakdown = QuestionBreakdown(
        arcs.reiterations, arcs.llm, arcs.connector, event_stream=arcs.events
    )
    first_state = await breakdown.start(arcs.query)
    steps = first_state["Steps"]

    await arcs.publish(
        Message(
            id=0, input=str(steps), history=first_state["History"],
            iterations=0, time=0, tokens_generated=0,
        ).model_dump(),
        direction="out",
    )

    if arcs.is_toggle_on(0):
        await _await_user_feedback(arcs, "Provide feedback on the breakdown.", id_=0)
        user = await arcs.events.pull("in")
        if user:
            response = (user.get("payload") or {}).get("input", "") if isinstance(user, dict) else ""
            refined = arcs.llm.invoke(
                f"{_PROMPT_QUESTION_REFINE}\n code:{steps}\nuser feedback : \n{response}"
            )
            steps = re.findall(r"!([^!]*)!", refined) or steps
            await arcs.publish(
                Message(
                    id=0, input=str(steps), history=[],
                    iterations=0, time=0, tokens_generated=0,
                ).model_dump(),
                direction="out",
                types="CHANGE",
            )

    if arcs.save:
        saved["breakdown"] = {"answer": steps, "history": first_state["History"]}

    generator = CodeGeneration(
        arcs.reiterations, arcs.llm, arcs.connector, event_stream=arcs.events
    )
    second_state = await generator.start(query=arcs.query, steps=steps)
    code_input = second_state["FinalCode"]

    await arcs.publish(
        Message(
            id=1, input=code_input, history=second_state["History"],
            iterations=second_state.get("Regenerate", 0) or 0,
            time=0, tokens_generated=0,
        ).model_dump(),
        direction="out",
    )

    if arcs.is_toggle_on(1):
        await _await_user_feedback(
            arcs, "Suggest edits or improvements for the generated code.", id_=1
        )
        user = await arcs.events.pull("in")
        if user:
            response = (user.get("payload") or {}).get("input", "") if isinstance(user, dict) else ""
            code_input = arcs.llm.invoke(
                f"{_PROMPT_CODE_REFINE}\n code:{code_input}\nuser feedback : \n{response}"
            )
            await arcs.publish(
                Message(
                    id=1, input=code_input, history=[],
                    iterations=0, time=0, tokens_generated=0,
                ).model_dump(),
                direction="out",
                types="CHANGE",
            )

    if arcs.save:
        saved["codeGen"] = {"answer": code_input, "history": second_state["History"]}

    # Materialise the per-collection venv now — only the large route
    # actually executes generated code, so we don't pay for it on the
    # other routes.
    venv_path = arcs.ensure_venv()
    tester = CodeTesting(
        reiterations=arcs.reiterations,
        venv=str(venv_path),
        llm=arcs.llm,
        connector=arcs.connector,
        toggled=arcs.is_toggle_on(2),
        timeout=arcs.timeout,
        collection=arcs.collection,
        libraries_dir=str(arcs.libraries_dir),
        event_stream=arcs.events,
        allow_install=arcs.allow_install,
        allowed_packages=arcs.allowed_packages,
    )
    third_state = await tester.start(query=arcs.query, code=code_input)

    final_message = Message(
        id=2,
        input=third_state["RefinedCode"],
        history=third_state["History"],
        iterations=third_state["Reiterations"],
        time=0,
        tokens_generated=0,
        artifacts=third_state.get("Artifacts", []),
    )
    await arcs.publish(final_message.model_dump(), direction="out")

    if arcs.save:
        saved["testing"] = {
            "answer": third_state["RefinedCode"],
            "history": third_state["History"],
        }
        saved["artifacts"] = third_state.get("Artifacts", [])
        arcs.save_run(saved)

    arcs.result.final_output = third_state["RefinedCode"]
    arcs.result.history = list(third_state["History"])
    arcs.result.artifacts = list(third_state.get("Artifacts", []))
    arcs.result.iterations = third_state["Reiterations"]

    await arcs.publish(
        final_message.model_dump(),
        direction="out",
        types="PROCESS_COMPLETE",
    )


async def _await_user_feedback(arcs: ARCs, prompt: str, id_: int) -> None:
    msg = Message(
        id=id_, input=prompt, history=[], iterations=0, time=0, tokens_generated=0
    )
    await arcs.publish(msg.model_dump(), direction="out", types="USER_INPUT_REQUEST")
    await asyncio.sleep(arcs.timeout)
