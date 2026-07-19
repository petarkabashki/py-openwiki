# Specification: TUI Dynamic Ingestion Forms

## Purpose
This capability defines how the OpenWiki TUI dynamically generates credentials setup panels depending on the configuration properties of the selected connector registry schemas.

## Requirements

### Requirement: Schema-Driven Credentials Forms
The TUI Ingestion configuration screen SHALL dynamically query the selected connector schema and render corresponding input fields for credential setup.

#### Scenario: Render single-token connector fields
- **WHEN** the user selects a connector requiring only a single API token (e.g. Slack connector)
- **THEN** the Ingestion panel SHALL mount exactly 1 credential input field.

#### Scenario: Render multi-parameter connector fields
- **WHEN** the user selects a connector requiring multiple fields (e.g. Git connector requiring URL, username, and token)
- **THEN** the Ingestion panel SHALL mount corresponding input fields for all parameters, showing appropriate labels and placeholders.
