import asyncio

from file_persistence import completions_db
from textual import work
from textual.binding import Binding
from textual.containers import Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, ProgressBar, Static


class GenerationScreen(Screen):
    AUTO_FOCUS = "#markdown"
    BINDINGS = [
        ("escape", "back", "Back"),
        Binding("1", "start('markdown')", show=False),
        Binding("2", "start('igdb_refresh')", show=False),
    ]
    busy = False

    def compose(self):
        yield Header()
        with VerticalScroll(classes="panel-scroll"):
            with Vertical(classes="panel"):
                yield Static("Content management", classes="heading")
                yield Button("[1] Generate Markdown files", id="markdown")
                yield Button("[2] Refresh all IGDB games", id="igdb_refresh")
                yield ProgressBar(id="progress", total=1, show_eta=False)
                yield Static("Ready", id="status", markup=False)
        yield Footer()

    def check_action(self, action, parameters):
        return not self.busy or action not in ("start", "back")

    def action_back(self):
        self.dismiss()

    def on_button_pressed(self, event: Button.Pressed):
        self.action_start(event.button.id)

    def action_start(self, task: str):
        if self.busy:
            return
        self.busy = True
        self.query(Button).set(disabled=True)
        self.refresh_bindings()
        self.run_task(task)

    @work
    async def run_task(self, task: str):
        func = (
            completions_db.generate_markdown_files
            if task == "markdown"
            else completions_db.refresh_all_igdb_games
        )
        bar = self.query_one(ProgressBar)
        status = self.query_one("#status", Static)
        bar.update(total=1, progress=0)
        status.update("Starting…")
        failures = []

        def update(current, total, message):
            bar.update(total=max(1, total), progress=current)
            status.update(f"{current}/{total}  {message}")
            if message.startswith("Error refreshing") or message.endswith("not found in IGDB."):
                failures.append(message)

        def progress(current, total, message):
            self.app.call_from_thread(update, current, total, message)

        try:
            await asyncio.to_thread(func, progress)
        except Exception as exc:
            status.update(f"Failed: {exc}")
        else:
            bar.update(total=1, progress=1)
            status.update(f"{len(failures)} failed. {failures[-1]}" if failures else "Complete")
        finally:
            self.busy = False
            self.query(Button).set(disabled=False)
            self.query_one(f"#{task}").focus()
            self.refresh_bindings()
