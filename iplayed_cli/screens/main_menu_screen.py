from file_persistence import has_pending_deploy
from screens.completions_screen import CompletionsScreen
from screens.config_review_screen import ConfigurationRevisionScreen
from screens.deploy_prompt_screen import DeployPromptScreen
from screens.generation_screen import GenerationScreen
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Static


class MainMenuScreen(Screen):
    AUTO_FOCUS = "#completions"

    BINDINGS = [
        Binding("1", "completions", show=False),
        Binding("2", "configurations", show=False),
        Binding("3", "content_management", show=False),
        ("escape", "quit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(classes="panel-scroll", can_focus=False):
            with Vertical(classes="panel"):
                yield Static("Main menu", classes="heading")
                yield Button("[1] Manage completions", id="completions")
                yield Button("[2] Review configuration", id="configurations")
                yield Button("[3] Content management", id="content_management")
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "completions":
            self.action_completions()
        elif event.button.id == "configurations":
            self.action_configurations()
        elif event.button.id == "content_management":
            self.action_content_management()

    def action_completions(self) -> None:
        self.app.push_screen(CompletionsScreen())

    def action_configurations(self) -> None:
        self.app.push_screen(ConfigurationRevisionScreen())

    def action_content_management(self) -> None:
        self.app.push_screen(GenerationScreen())

    def action_quit(self) -> None:
        if has_pending_deploy():
            self.app.push_screen(DeployPromptScreen(), self._finish_quit)
            return
        self.app.exit()

    def _finish_quit(self, _: str | None) -> None:
        self.app.exit()
