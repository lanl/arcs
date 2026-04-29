"""Build a custom agentic graph using the research-style framework.

This mirrors the original ``AgenticSystem`` example from the paper: a
two-node pipeline that breaks down a coding question and then implements
the solution. Use it as a template when porting research experiments
into ARCS.
"""

from __future__ import annotations

from arcs.framework import AgenticSystem


def main() -> None:
    system = AgenticSystem()

    system.add_node(
        instructions="Break this coding task into 3 numbered steps. Be terse.",
        cot=None,
        name="break",
    )
    system.add_node(
        instructions="Write Python code that performs each of the steps.",
        cot=None,
        name="code",
        input_nodes=[("Question", "question"), ("Steps", "break")],
        is_end_node=True,
    )

    system.add_edge("break", "code")
    system.define_start("break")

    answer = system.generate_answer(
        "Write a function that returns the nth Fibonacci number.",
        starting=True,
    )
    print(answer)


if __name__ == "__main__":
    main()
