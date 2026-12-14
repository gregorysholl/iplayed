import config
from textual.containers import Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Static


class ConfigurationRevisionScreen(Screen):
    AUTO_FOCUS = "#confirm"
    BINDINGS = [("escape", "app.pop_screen", "Back")]

    def compose(self):
        yield Header()
        with VerticalScroll(classes="panel-scroll"):
            with Vertical(id="config-panel", classes="panel"):
                yield Static("Configuration", classes="heading")
                yield Static("Content directory", classes="heading")
                yield Static(config.SSG_CONTENT_DIRECTORY, markup=False)
                yield Static("Static site generator directory", classes="heading")
                yield Static(config.SSG_DIRECTORY, markup=False)
                yield Static(
                    "Content management generates Markdown for each game and copies the public "
                    "completions file to the site. Edit .env to change these paths."
                )
        yield Button("Back", id="confirm")
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss()
