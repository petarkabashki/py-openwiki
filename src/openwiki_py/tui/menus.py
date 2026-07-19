from textual.widgets import ListView, ListItem, Label
from textual.containers import Vertical
from typing import Any, Callable, List, Dict

class SelectionMenu(Vertical):
    """A beautiful scrollable selection menu for providers or models."""
    
    def __init__(
        self,
        title: str,
        options: List[Dict[str, str]],
        on_select: Callable[[str], Any],
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.title_text = title
        self.options = options  # list of {"id": str, "label": str, "description": str}
        self.on_select = on_select
        
    BINDINGS = [
        ("escape", "dismiss", "Dismiss"),
    ]

    def action_dismiss(self) -> None:
        self.remove()

    def compose(self):
        yield Label(self.title_text, classes="menu-title")
        
        items = []
        for opt in self.options:
            desc = f" ({opt['description']})" if opt.get("description") else ""
            item_label = f"{opt['label']}{desc}"
            # ListView expects items to have a unique ID, let's set it
            items.append(ListItem(Label(item_label), id=opt["id"]))
            
        yield ListView(*items, id="menu-list")
        yield Label("Use arrows/Enter to select, Esc to close.", classes="menu-footer")

    def on_mount(self) -> None:
        self.query_one("#menu-list").focus()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if event.item.id is not None:
            self.on_select(event.item.id)
            self.remove()
