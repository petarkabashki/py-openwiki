## Context

The OpenWiki TUI application is built on the Textual framework. Its test pipeline uses the Textual `Pilot` testing interface to simulate user keystrokes, button presses, and DOM queries. To support comprehensive integration testing of configuration saving, the tests need to read/write `.env` and `onboarding.json` files. Since the application logic resolved pathing to the home directory (`~/.openwiki/`), running scenario tests directly would alter the user's active configurations.

Furthermore, a bug in `src/openwiki_py/tui/app.py` blocks the streaming assistant responses in TUI by filtering out any text events marked with `source="subgraph"`. This occurs because graph execution wraps model calls in middleware pipelines, classifying model streaming runs as subgraphs.

## Goals / Non-Goals

**Goals:**
- Implement a pytest fixture `isolated_tui_env` that mocks package-level directory/path variables to run TUI tests in an isolated, safe temp directory.
- Implement `/model <model-id>` slash command tests verifying that TUI headers update and `.env` files are updated.
- Implement `/api-key` slash command tests verifying password masking and `.env` credentials writing.
- Implement multi-step `OnboardingScreen` and `IngestionScreen` flow tests, simulating user choices and configuration validation.
- Fix the streaming text filtering bug in `app.py` so that both `"main"` and `"subgraph"` stream events print to the chat window.

**Non-Goals:**
- Querying live AI endpoints during automated test runs (these unit tests will mock dependencies and return values).
- Testing all model provider setup combinations (validation is scoped to standard provider steps like `openai` and `bedrock`).

## Decisions

### Decision 1: Package-level Path Mocking
We choose to mock module path variables (`openwiki_py.env.openwiki_env_dir`, etc.) using `mock.patch` inside a fixture, instead of overriding the `$HOME` environment variable.
- *Alternatives considered*: Overriding `os.environ["HOME"]`. However, this can interfere with other pytest fixtures, subprocess executions, or system files. 
- *Rationale*: Patching the specific module paths is targeted, does not modify shell environment states, and ensures that all files are created in Python's built-in `tmp_path`.

### Decision 2: Streaming Event Source Acceptance
We update the TUI's event stream handler to accept both `"main"` and `"subgraph"` text sources.
- *Alternatives considered*: Modifying the `stream_adapter.py` event parser logic to re-classify main model runs inside middleware as `"main"`.
- *Rationale*: A run event inside middleware chains is technically a subgraph run. Changing the classification logic could break capabilities that rely on subgraph/main separation. Allowing the TUI stream handler to display both sources is a cleaner, safer fix.

## Risks / Trade-offs

- **[Risk]** Mock paths could miss a newly introduced configuration file path.
  - *Mitigation*: Ensure any new config file paths in `onboarding.py` or `env.py` are resolved relative to the patched `openwiki_home_dir` or `openwiki_env_dir` references.
- **[Risk]** Onboarding modal sequence might change.
  - *Mitigation*: The test uses helper methods that query step labels dynamically rather than hardcoding static array indices.
