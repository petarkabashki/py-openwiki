## Context

Automated tests and manual runs on tight terminal screen configurations highlighted two key failure modes in the OpenWiki TUI:
1. When the backend agent execution throws a connection error (such as a 502 Bad Gateway), the TUI does not display any response block in the main chat history.
2. The `OnboardingScreen` setup wizard layout uses a static-size container. In small terminal screens, this container overflows, locking buttons/inputs out of the viewport bounds.

## Goals / Non-Goals

**Goals:**
- Implement error message rendering in `ChatHistory` when LLM runs fail.
- Convert the onboarding wizard container to use scrollbars when terminal height is limited.
- Implement robust pytest scenario coverage validating these conditions.

**Non-Goals:**
- Custom recovery actions (like auto-retries).
- Rearchitecting the layout from scratch.

## Decisions

### 1. Visual Error Card Appending
- **Choice**: Catch exceptions in the stream runner task of `OpenWikiApp` and append a styled `ChatMessage` to the chat log marked with a red error accent.
- **Alternatives**: Do not show a chat block (status quo), which makes failures invisible to the end user.
- **CSS Styling**:
  ```css
  ChatMessage.error {
      background: #1c1010;
      border: solid #ff5555;
      color: #ff8888;
  }
  ```

### 2. Scrollable Onboarding Panel Layout
- **Choice**: Replace `Vertical` with `VerticalScroll` for `#onboarding-panel` inside `screens.py`. Add CSS rule `max-height: 80vh` or `max-height: 90%` to ensure it resizes gracefully.
- **Alternatives**: Split onboarding steps into even more pages, which complicates step-navigation state machines.

## Risks / Trade-offs

- **[Risk]** Large scrollbars could clutter the onboarding screen on tiny layouts.
  - *Mitigation*: Enable `scrollbar-size: 1;` or let Textual auto-manage the scrollbars.
