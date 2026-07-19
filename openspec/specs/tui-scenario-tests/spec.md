# Specification: TUI Scenario Tests

## Purpose
This capability defines the automated scenario tests for the interactive OpenWiki TUI interface, verifying command execution, config persistence, masked credential dialogs, and first-time setup wizards.

## Requirements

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

### Requirement: Model Execution Failure Rendering
The TUI application SHALL render an error message block directly in the ChatHistory column when a model run fails or encounters an exception.

#### Scenario: Displaying gateway failure in chat
- **WHEN** the user sends a message that causes the backend agent run to fail with a connection or API error
- **THEN** the TUI SHALL append a styled ChatMessage element to ChatHistory displaying the warning icon and error details.

### Requirement: Scrollable Onboarding Wizard
The onboarding wizard dialog panel SHALL be scrollable to prevent rendering out-of-bounds when screen space is constrained.

#### Scenario: Running onboarding wizard in a small terminal window
- **WHEN** the onboarding screen is mounted in a terminal with less than 28 rows of height
- **THEN** the onboarding card panel SHALL display a vertical scrollbar to allow the user to reach the Next button.
