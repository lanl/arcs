# Contributing to ARCS

**ARCS** — *Agentic Retrieval-Augmented Code Synthesis with Iterative Refinement*
© 2025. Triad National Security, LLC. Released under **GPLv3+**.
LANL Open-Source Disclosure Reference: **O4936**.

Thanks for considering a contribution! ARCS welcomes patches, examples,
and bug reports. By contributing, you agree that your contributions
will be licensed under the same GPLv3+ terms as the project (see
[LICENSE](LICENSE)).

## Development setup

```bash
git clone https://github.com/lanl/arcs.git
cd arcs
python -m venv .venv && source .venv/bin/activate
pip install -e .[server,dev]
```

Frontend:

```bash
cd apps/web && npm install
```

## Workflow

1. Fork and create a branch from `main`.
2. Run the test suite locally:

   ```bash
   make test
   make lint
   make type
   ```
3. Open a pull request describing the change.

## Style

* Keep changes small and focused. One PR, one concern.
* Public APIs need docstrings — terse but clear about *why*, not just
  *what*.
* Add tests for new behaviour. Prefer in-memory fakes
  (`tests/conftest.py`) over recorded HTTP fixtures.
* Run `make fmt` before pushing; CI checks `ruff` formatting.

## Project layout

See [docs/architecture.md](docs/architecture.md) for an overview of the
package structure and the responsibilities of each layer.

## Reporting bugs

Open an issue with:

* a minimal reproduction (script or curl),
* the expected vs actual behaviour,
* your environment (`python -V`, OS, relevant `pip freeze` lines).

## Security

Found something that looks like a vulnerability? Don't open a public
issue. Email the maintainers (see `pyproject.toml` for contact) and
we'll respond within five business days.
