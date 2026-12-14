import asyncio

from deployment import deploy_completions
from file_persistence import clear_pending_deploy
from screens.confirm_screen import ConfirmScreen
from textual import work
from textual.containers import Horizontal, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Input, Static


class DeployPromptScreen(ModalScreen[str]):
    AUTO_FOCUS = "#deploy-message"
    BINDINGS = [("escape", "postpone", "Postpone")]
    busy = False

    def compose(self):
        with VerticalScroll(classes="dialog", can_focus=False):
            yield Static("Pending deploy · completions.json")
            yield Input(placeholder="Deploy message", id="deploy-message")
            yield Static("", id="deploy-status", markup=False)
            with Horizontal():
                yield Button("Deploy now", id="deploy", variant="primary")
                yield Button("Postpone", id="postpone")
                yield Button("Delete marker", id="delete-marker", variant="error")

    def on_resize(self, event):
        self.query_one(".dialog").set_class(event.size.width < 58, "compact")

    def on_button_pressed(self, event: Button.Pressed):
        if self.busy:
            return
        if event.button.id == "deploy":
            self.action_deploy()
        elif event.button.id == "postpone":
            self.action_postpone()
        else:
            self.app.push_screen(ConfirmScreen("Delete the pending deploy marker?"), self.delete_marker)

    def on_input_submitted(self, event: Input.Submitted):
        self.action_deploy()

    def action_deploy(self):
        if self.busy:
            return
        field = self.query_one(Input)
        message = field.value.strip()
        status = self.query_one("#deploy-status", Static)
        if not message:
            status.update("Deploy message is required.")
            field.focus()
            return
        self.busy = True
        self.query("Input, Button").set(disabled=True)
        status.update("Deploying completions.json…")
        self.deploy(message)

    @work
    async def deploy(self, message):
        try:
            await asyncio.to_thread(deploy_completions, message)
        except Exception as exc:
            self.busy = False
            self.query("Input, Button").set(disabled=False)
            self.query_one("#deploy-status", Static).update(f"Deploy failed: {exc}")
            self.query_one(Input).focus()
        else:
            self.dismiss("deployed")

    def action_postpone(self):
        if not self.busy:
            self.dismiss("postponed")

    def delete_marker(self, confirmed):
        if confirmed:
            try:
                clear_pending_deploy()
            except OSError as exc:
                self.notify(str(exc), severity="error")
            else:
                self.dismiss("deleted")
