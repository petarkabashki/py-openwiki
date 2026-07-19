## Context

The static `SuggestFromList` is insufficient for parameters because options change dynamically depending on the selected provider. A custom `Suggester` allows real-time state lookup (e.g. querying active models of `self.app.provider`).

## Goals / Non-Goals

**Goals:**
- Replace `SuggestFromList` with a custom `OpenWikiCommandSuggester`.
- Parse inputs starting with `/model ` or `/provider ` and query the app's state for recommendations.
- Add tests verifying autocompletion outputs.

**Non-Goals:**
- Fuzzy matching or ranking algorithms (keep matching prefix-based).

## Decisions

### 1. Custom `OpenWikiCommandSuggester` subclass
- **Choice**: Subclass `textual.suggester.Suggester` and override `get_suggestion`.
- **Implementation**:
  ```python
  class OpenWikiCommandSuggester(Suggester):
      async def get_suggestion(self, value: str) -> Optional[str]:
          if value.startswith("/model "):
              # Extract prefix and suggest matching model ID
              ...
          elif value.startswith("/provider "):
              # Extract prefix and suggest matching provider ID
              ...
          # Fallback to standard base commands
  ```
- **Alternatives**: None—subclassing `Suggester` is Textual's standard mechanism.

## Risks / Trade-offs

- **[Risk]** Autocomplete queries could hit performance issues if they involve blocking calls.
  - *Mitigation*: Keep checks localized to static provider constants and active app configuration properties (no network calls).
