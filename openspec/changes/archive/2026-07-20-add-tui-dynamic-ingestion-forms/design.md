## Context

The current `IngestionScreen` is hardcoded to toggle a single `#credential-input` field. To support various connectors with different credentials (e.g. databases requiring Host/Port/User/Pass, Git repositories requiring URL/Username/Token), the layout must dynamically mount input fields matching the selected connector registry requirements.

## Goals / Non-Goals

**Goals:**
- Replace `#credential-input` with a dynamic form container `Vertical(id="credentials-form")`.
- Extract configuration credentials schema from `openwiki_py.connectors.registry`.
- Mount corresponding input fields inside the form container dynamically on selection.
- Implement tests verifying multi-input mounting.

**Non-Goals:**
- Validating token correctness against connector host endpoints during setup.

## Decisions

### 1. Dynamic Form Container mounting
- **Choice**: Clear and re-populate a `Vertical` container with pairs of `Label` + `Input` widgets.
- **CSS Styling**:
  ```css
  Vertical#credentials-form {
      height: auto;
      margin-bottom: 2;
  }
  ```

### 2. Aggregating values
- **Choice**: Maintain a mapping of input IDs to credential parameter keys. On submit, loop through children and extract values.

## Risks / Trade-offs

- **[Risk]** Large forms can exceed screen viewport heights.
  - *Mitigation*: The ingestion dialog panel should also inherit `VerticalScroll` behavior similar to the onboarding card.
