from data_schema import DataEntry
from file_persistence import completions_db
from igdb import search_igdb_game
from textual import work
from textual.binding import Binding
from textual.containers import Horizontal
from textual.screen import Screen
from textual.widgets import Footer, Header, Input, Static
from widgets.game_data_table import CompletionsTable, GameDataTableBase, RemoteResultsTable, SortType


class CompletionsScreen(Screen):
    AUTO_FOCUS = "#completions-table"
    BINDINGS = [
        ("escape", "back", "Back"),
        ("f", "filter_by_text", "Filter"),
        Binding("ctrl+f", "filter_by_text", show=False),
        ("g", "force_remote_search", "IGDB"),
    ]

    def compose(self):
        yield Header()
        self.search = Input(placeholder="Filter by game name…", id="filter_input")
        self.search.display = False
        yield self.search
        with Horizontal(id="results"):
            self.local = CompletionsTable(id="completions")
            self.remote = RemoteResultsTable(id="remote")
            self.remote.display = False
            yield self.local
            yield self.remote
        yield Footer(show_command_palette=False, compact=True)

    def on_mount(self):
        self.query_text = ""
        self.local.last_sort_type = SortType.NAME
        self.local.load(completions_db.completions)

    def on_resize(self, event):
        self.query_one("#results").set_class(event.size.width < 110, "stacked")

    def on_game_data_table_base_changed(self, event: GameDataTableBase.Changed):
        self.local.load(completions_db.search(self.query_text))

    def action_filter_by_text(self):
        self.search.display = True
        self.search.focus()

    def reset_remote(self):
        self.workers.cancel_group(self, "search")
        self.remote.display = False
        self.local.display = True

    def on_input_submitted(self, event: Input.Submitted):
        self.reset_remote()
        self.query_text = event.value.strip()
        self.local.load(completions_db.search(self.query_text), cursor_row=0)
        if self.query_text and not self.local.data:
            self.remote_search(self.query_text)
        else:
            self.local.table.focus()

    def action_force_remote_search(self):
        query = self.search.value.strip()
        if query:
            self.remote_search(query)
        else:
            self.action_filter_by_text()

    @work(exclusive=True, group="search")
    async def remote_search(self, query):
        self.local.display = bool(self.local.data)
        self.remote.display = True
        self.remote.load([])
        status = self.remote.query_one(Static)
        status.update("Searching IGDB…")
        self.remote.table.focus()
        try:
            games = await search_igdb_game(query)
        except Exception:
            status.update("IGDB search failed · G to retry")
            return
        self.remote.load([DataEntry.from_base_igdb_game(game) for game in games], cursor_row=0)
        if not games:
            status.update("No IGDB results · F to edit search")

    def action_back(self):
        if self.search.display or self.remote.display:
            self.reset_remote()
            self.search.value = self.query_text = ""
            self.search.display = False
            self.local.load(completions_db.completions)
            self.local.table.focus()
        else:
            self.dismiss()
