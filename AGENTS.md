# Repository Guidelines

## Project Structure & Module Organization
`src/beatbuddy/` contains the Python package: CLI, API bridge, orchestration, validation, and agent implementations under `src/beatbuddy/agents/`. The web UI lives in `src/beatbuddy/ui/` (Next.js + TypeScript), while `src-tauri/` holds the desktop wrapper and icons. Shared configs live in `configs/`, developer docs in `docs/`, and automated tests in `tests/`. Treat `_tmp_repo_audit*` as reference artifacts, not active product code.

## Build, Test, and Development Commands
Install backend dependencies with `python -m pip install -e ".[dev]"`.

- `python -m beatbuddy.api.main` starts the FastAPI backend locally.
- `python -m pytest -q` runs the Python test suite.
- `python -m ruff check .` lint-checks Python sources; add `--fix` for safe autofixes.
- `cd src/beatbuddy/ui && npm install && npm run dev` starts the Next.js UI.
- `cd src/beatbuddy/ui && npm run build` creates a production frontend build.
- `.\scripts\build-backend.ps1` packages the Windows backend binary for Tauri.
- `cd src/beatbuddy/ui && npm run tauri build` creates the desktop app after the backend binary is built.

## Coding Style & Naming Conventions
Target Python 3.12. Use 4-space indentation, 100-character lines, and double quotes; `ruff` enforces the repository defaults. Keep Python modules and functions in `snake_case`, classes and Pydantic models in `PascalCase`, and React components in `PascalCase` files such as `PipelineMap.tsx`. Use `camelCase` for TypeScript hooks, store actions, and helper functions. When changing API payloads, keep `src/beatbuddy/models.py` and the UI service/store types synchronized.

## Testing Guidelines
Write tests with `pytest` in `tests/` using `test_*.py` filenames. Reuse shared fixtures from `tests/conftest.py` and sample data from `tests/fixtures/`. Add or update tests for any change in agent behavior, CLI commands, API contracts, or serialization. There is no documented coverage gate, but touched logic should ship with direct regression coverage.

## Commit & Pull Request Guidelines
Recent history follows Conventional Commit prefixes such as `feat:`, `fix:`, `docs:`, and `chore:`. Keep subjects short, imperative, and scoped to one change. PRs should include a concise summary, linked issue or task, the commands you ran to verify the change, and screenshots or short clips for UI or Tauri updates. Call out config changes, generated binaries, or manual validation steps explicitly.
