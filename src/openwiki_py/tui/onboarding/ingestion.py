import os
import datetime
from typing import Any, Dict, List, Optional, Callable
from textual.screen import Screen
from textual.widgets import Label, Input, ListView, ListItem, Button, Footer
from textual.containers import Vertical, Horizontal
from textual.app import ComposeResult
from openwiki_py.connectors.registry import create_connector_registry
from openwiki_py.onboarding import save_openwiki_onboarding_config, read_openwiki_onboarding_config

class IngestionScreen(Screen):
    CSS = """
    IngestionScreen {
        background: #0d0e15;
        align: center middle;
    }
    
    Vertical#ingestion-panel {
        width: 75;
        height: auto;
        border: double #8257e5;
        background: #121214;
        padding: 2 4;
    }
    
    .ingestion-title {
        color: #a88df2;
        text-style: bold;
        margin-bottom: 1;
        content-align: center middle;
    }
    
    .ingestion-info {
        margin-bottom: 2;
        color: #e1e1e6;
        content-align: center middle;
    }
    
    Vertical#credentials-form {
        height: auto;
        margin-bottom: 2;
    }
    
    Vertical#credentials-form Label {
        margin-top: 1;
        color: #a88df2;
    }
    
    Vertical#credentials-form Input {
        background: #202024;
        color: #e1e1e6;
        border: solid #8257e5;
        margin-bottom: 1;
    }
    
    ListView#connector-list {
        background: #202024;
        border: solid #202024;
        margin-bottom: 2;
        height: auto;
        max-height: 12;
    }
    
    ListItem {
        padding: 0 1;
    }
    
    ListItem:focus {
        background: #8257e5;
        color: #ffffff;
    }
    
    Horizontal#ingestion-buttons {
        height: auto;
        align: center middle;
        margin-top: 1;
    }
    
    Button {
        margin: 0 1;
    }
    """

    def __init__(self, on_complete: Optional[Callable[[List[Dict[str, Any]]], None]] = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self.on_complete = on_complete
        self.registry = create_connector_registry()
        self.selected_connector_ids: List[str] = []
        self.temp_credentials: Dict[str, str] = {}
        self.active_connector_id: Optional[str] = None
        self.active_env_index: int = 0
        self.active_env_keys: List[str] = []

    def compose(self) -> ComposeResult:
        with Vertical(id="ingestion-panel"):
            yield Label("INGESTION CONFIGURATION", id="ingestion-title", classes="ingestion-title")
            yield Label("Select connectors to enable for ingestion:", id="ingestion-info", classes="ingestion-info")
            yield ListView(id="connector-list")
            yield Vertical(id="credentials-form")
            with Horizontal(id="ingestion-buttons"):
                yield Button("Back", id="btn-ingestion-back", variant="default")
                yield Button("Save & Complete", id="btn-ingestion-save", variant="primary")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#credentials-form", Vertical).visible = False
        self.render_view()
    def render_view(self) -> None:
        title_label = self.query_one("#ingestion-title", Label)
        info_label = self.query_one("#ingestion-info", Label)
        list_widget = self.query_one("#connector-list", ListView)
        form_container = self.query_one("#credentials-form", Vertical)
        save_btn = self.query_one("#btn-ingestion-save", Button)

        for child in list(form_container.children):
            child.remove()
        form_container.visible = False
        list_widget.visible = False
        list_widget.clear()

        if self.active_connector_id is None:
            # Main View: List connectors
            title_label.update("INGESTION CONFIGURATION")
            info_label.update("Select connectors to enable for ingestion:")
            
            for cid, conn in self.registry.items():
                status = "[x] Configured" if cid in self.selected_connector_ids else "[ ] Click to Enable"
                list_widget.append(ListItem(Label(f"{conn['displayName']} {status}"), id=cid))
                
            list_widget.visible = True
            list_widget.focus()
            save_btn.label = "Save & Complete"
        else:
            # Sub-View: Dynamically populate credentials form
            conn = self.registry[self.active_connector_id]
            title_label.update(f"CONFIGURE {conn['displayName'].upper()}")
            info_label.update("Provide credential values below:")
            
            for env_key in self.active_env_keys:
                val = self.temp_credentials.get(env_key, os.environ.get(env_key, ""))
                label = Label(f"{env_key}:")
                inp = Input(
                    value=val,
                    placeholder=f"Value for {env_key}...",
                    password=True,
                    id=f"input-{env_key}"
                )
                form_container.mount(label, inp)
                
            form_container.visible = True
            save_btn.label = "Save Credentials"
            def focus_first():
                try:
                    form_container.query_one(Input).focus()
                except Exception:
                    pass
            self.call_after_refresh(focus_first)

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        cid = event.item.id
        if cid is not None:
            conn = self.registry[cid]
            if conn["requiredEnv"]:
                self.active_connector_id = cid
                self.active_env_keys = conn["requiredEnv"]
                self.active_env_index = 0
                self.render_view()
            else:
                # No credentials needed, toggle selection status
                if cid in self.selected_connector_ids:
                    self.selected_connector_ids.remove(cid)
                else:
                    self.selected_connector_ids.append(cid)
                self.render_view()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        event.stop()
        self.handle_credential_submit()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-ingestion-back":
            if self.active_connector_id is not None:
                self.active_connector_id = None
                self.render_view()
            else:
                self.dismiss(None)
                
        elif event.button.id == "btn-ingestion-save":
            if self.active_connector_id is not None:
                self.handle_credential_submit()
            else:
                self.save_and_complete()

    def handle_credential_submit(self) -> None:
        if self.active_connector_id is None:
            return
            
        form_container = self.query_one("#credentials-form", Vertical)
        for env_key in self.active_env_keys:
            try:
                inp = form_container.query_one(f"#input-{env_key}", Input)
                val = inp.value.strip()
                if val:
                    self.temp_credentials[env_key] = val
            except Exception:
                pass
                
        if self.active_connector_id not in self.selected_connector_ids:
            self.selected_connector_ids.append(self.active_connector_id)
            
        self.active_connector_id = None
        self.render_view()

    def save_and_complete(self) -> None:
        # Save temp credentials to session environment
        for k, v in self.temp_credentials.items():
            os.environ[k] = v

        # Build sourceInstances
        source_instances = []
        for cid in self.selected_connector_ids:
            conn = self.registry[cid]
            source_instances.append({
                "connectorId": cid,
                "id": f"{cid}-0",
                "name": conn["displayName"],
                "connectedAt": datetime.datetime.utcnow().isoformat() + "Z",
            })

        # Load existing onboarding config, merge and save
        import asyncio
        async def merge_and_save():
            config = await read_openwiki_onboarding_config()
            config["sourceInstances"] = source_instances
            await save_openwiki_onboarding_config(config)
            return config

        loop = asyncio.get_event_loop()
        loop.create_task(merge_and_save())
        
        # We can wait for it or yield
        if self.on_complete:
            self.on_complete(source_instances)
            
        self.dismiss(source_instances)
