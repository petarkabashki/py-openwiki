## ADDED Requirements

### Requirement: Isolated Test Environment
The TUI scenario testing system SHALL run within an isolated test directory environment. It MUST NOT write any files or modify configuration settings in the user's active `~/.openwiki/` config directory.

#### Scenario: Test run isolation
- **WHEN** any automated TUI scenario test runs
- **THEN** all `.env`, `onboarding.json`, and instruction file reads/writes MUST be contained entirely within a temporary directory.

### Requirement: Model Customization and Persistence
The TUI application SHALL support changing the active LLM model ID via the `/model <model-id>` slash command and persist it to the configuration file.

#### Scenario: Switching model via slash command
- **WHEN** the user types `/model gemini-2.5-pro` in the TUI input box and hits Enter
- **THEN** the active model in the header SHALL update to `gemini-2.5-pro` and the config `OPENWIKI_MODEL_ID` SHALL be persisted to the `.env` configuration file.

### Requirement: Masked Credentials Input
The TUI application SHALL mask key credentials (e.g. API keys) in the input field when prompting the user for them.

#### Scenario: Input masking for API keys
- **WHEN** the user executes the `/api-key` or `/langsmith-key` slash commands
- **THEN** the input widget SHALL switch to password mode (masking typed characters) and toggle back to regular text input after key submission.

### Requirement: Programmatic Onboarding Navigation
The TUI onboarding wizard SHALL support programmatic step transitions and advance to the ingestion configuration screen.

#### Scenario: Onboarding wizard flow
- **WHEN** a user fills out and submits inputs across all onboarding wizard steps (Run mode, LLM Provider, API Key, Model selection, LangSmith keys)
- **THEN** the wizard SHALL save the configuration variables, close, and push the Ingestion Screen onto the active screen stack.
