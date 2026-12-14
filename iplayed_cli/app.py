from file_persistence import has_pending_deploy
from screens.deploy_prompt_screen import DeployPromptScreen
from screens.main_menu_screen import MainMenuScreen
from textual.app import App


class IPlayedCLI(App):
    CSS_PATH = "app.tcss"
    TITLE = "iPlayed CLI"

    def on_mount(self) -> None:
        self.theme = "gruvbox"
        super().push_screen(MainMenuScreen())
        if has_pending_deploy():
            self.push_screen(DeployPromptScreen())


if __name__ == "__main__":
    IPlayedCLI().run()
