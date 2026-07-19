## ADDED Requirements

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
