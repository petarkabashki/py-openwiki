# Specification: TUI Autocomplete

## Purpose
This capability defines the real-time command parameter autocompletion system inside the OpenWiki TUI, suggesting LLM models, providers, and commands dynamically based on active runtime states.

## Requirements

### Requirement: Command Param Autocompletion
The TUI input field SHALL dynamically suggest argument options in real-time when the user enters a command requiring arguments.

#### Scenario: Provider parameter suggestions
- **WHEN** the user types `/provider ` in the chat input widget
- **THEN** the suggester SHALL return list options containing all registered providers (openai, openrouter, gemini, etc.).

#### Scenario: Model parameter suggestions
- **WHEN** the user types `/model ` in the chat input widget
- **THEN** the suggester SHALL return list options containing all default model IDs registered for the active provider.
