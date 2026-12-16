from datetime import date
from enum import Enum

import humanize
from data_schema import DataEntry
from file_persistence import completions_db
from rich.text import Text
from screens.confirm_screen import ConfirmScreen
from screens.data_entry_screen import DataEntryScreen
from textual.binding import Binding
from textual.message import Message
from textual.widget import Widget
from textual.widgets import DataTable, Static


class SortType(Enum):
    NAME = "name"
    RATING = "rating"
    COMPLETION_DATE = "completion_date"
    RELEASE_DATE = "release_date"
    HOURS_PLAYED = "hours_played"


SORT_KEYS = {
    SortType.NAME: lambda entry: entry.game.name.casefold(),
    SortType.RATING: lambda entry: entry.completion.rating or 0,
    SortType.HOURS_PLAYED: lambda entry: entry.completion.hours_played or 0,
    SortType.COMPLETION_DATE: lambda entry: entry.completion.completed_at,
    SortType.RELEASE_DATE: lambda entry: entry.game.released_at or date.min,
}


class GameDataTableBase(Widget):
    class Changed(Message):
        """Refresh local results after a save or deletion in either table."""

    BINDINGS = [
        ("e", "edit_completion", "Edit"),
        Binding("z", "edit_completion", show=False),
    ]
    title = "IGDB"
    columns = ("Game", "Platforms", "ID")
    sort_types = (SortType.NAME,)
    name_width = 30
    compact = False

    def __init__(self, id: str, **kwargs):
        super().__init__(id=id, **kwargs)
        self.data: list[DataEntry] = []
        self.last_sort_type = None
        self.last_sort_reverse = False
        self.table = DataTable(cursor_type="row", id=f"{id}-table")

    def compose(self):
        yield Static(self.title, markup=False)
        yield self.table

    def get_selected_entry(self) -> DataEntry | None:
        row = self.table.cursor_row
        return self.data[row] if 0 <= row < len(self.data) else None

    def cells(self, entry):
        return Text(entry.game.name), Text(", ".join(p.name for p in entry.game.platforms)), str(entry.game.id)

    def on_resize(self, event):
        # Rebuild only at breakpoints, not for each column of a live resize.
        self.compact = event.size.width < 70
        if self.compact:
            width = 21
        elif event.size.width < 110:
            width = 30
        else:
            width = 50
        if width != self.name_width:
            self.name_width = width
            if self.data:
                self.load(self.data)

    def load(self, data: list[DataEntry], cursor_row: int | None = None):
        selected = self.get_selected_entry()
        self.data = list(data)
        if self.last_sort_type:
            self.data.sort(key=SORT_KEYS[self.last_sort_type], reverse=self.last_sort_reverse)
        if cursor_row is None:
            cursor_row = next(
                (i for i, entry in enumerate(self.data) if selected and entry.game.id == selected.game.id),
                self.table.cursor_row,
            )
        self.table.clear(columns=True)
        columns = self.columns[:2] if self.compact else self.columns
        for index, label in enumerate(columns):
            if index < len(self.sort_types) and self.sort_types[index] == self.last_sort_type:
                label += " ↓" if self.last_sort_reverse else " ↑"
            self.table.add_column(label, width=self.name_width if index == 0 else None)
        for entry in self.data:
            cells = self.cells(entry)
            cells[0].truncate(self.name_width, overflow="ellipsis")
            self.table.add_row(*cells[:len(columns)], key=entry.game.id)
        if self.data:
            self.table.move_cursor(row=min(cursor_row, len(self.data) - 1), column=0, animate=False)
        count = str(len(self.data)) if self.data else "No results"
        self.query_one(Static).update(f"{self.title} · {count}")
        self.refresh_bindings()

    def sort(self, sort_type):
        self.last_sort_reverse = (
            not self.last_sort_reverse if sort_type == self.last_sort_type else sort_type != SortType.NAME
        )
        self.last_sort_type = sort_type
        self.load(self.data)

    def action_sort_by_name(self):
        self.sort(SortType.NAME)

    def on_data_table_header_selected(self, event: DataTable.HeaderSelected):
        if event.column_index < len(self.sort_types):
            self.sort(self.sort_types[event.column_index])

    def check_action(self, action, parameters):
        return bool(self.data)

    def on_data_table_row_selected(self, event: DataTable.RowSelected):
        self.action_edit_completion()

    def action_edit_completion(self):
        selected = self.get_selected_entry()
        if selected and self.table.has_focus:
            saved = completions_db.get_game_by_id(selected.game.id)
            self.app.push_screen(
                DataEntryScreen(saved or selected, existing=saved is not None), self.on_data_entry_view_close
            )

    def on_data_entry_view_close(self, result):
        if result is not None:
            self.post_message(self.Changed())
        self.table.focus()


class CompletionsTable(GameDataTableBase):
    title = "Completions"
    columns = ("Game (N)", "Hours (W)", "Rating (R)", "Completed (Q)", "Released (Y)", "Platforms")
    sort_types = (SortType.NAME, SortType.HOURS_PLAYED, SortType.RATING, SortType.COMPLETION_DATE, SortType.RELEASE_DATE)
    BINDINGS = [
        ("x", "delete", "Del"),
        Binding("n", "sort_by_name", show=False),
        Binding("w", "sort_by_hours_played", show=False),
        Binding("y", "sort_by_release_date", show=False),
        Binding("q", "sort_by_completion_date", show=False),
        Binding("r", "sort_by_rating", show=False),
    ]

    def cells(self, entry):
        completion = entry.completion
        return (
            Text(entry.game.name),
            f"{completion.hours_played:g}" if completion.hours_played is not None else "—",
            str(completion.rating) if completion.rating is not None else "—",
            humanize.naturaldate(completion.completed_at),
            entry.game.released_at.isoformat() if entry.game.released_at else "—",
            Text(", ".join(completion.played_platforms_names) or "—"),
        )

    def action_sort_by_hours_played(self):
        self.sort(SortType.HOURS_PLAYED)

    def action_sort_by_completion_date(self):
        self.sort(SortType.COMPLETION_DATE)

    def action_sort_by_release_date(self):
        self.sort(SortType.RELEASE_DATE)

    def action_sort_by_rating(self):
        self.sort(SortType.RATING)

    def action_delete(self):
        selected = self.get_selected_entry()
        if not selected or not self.table.has_focus:
            return

        def delete(confirmed):
            if confirmed:
                try:
                    completions_db.delete_completion(selected.game.id)
                except OSError as exc:
                    self.notify(f"Delete failed: {exc}", severity="error")
                else:
                    self.post_message(self.Changed())

        self.app.push_screen(ConfirmScreen(f"Delete completion for {selected.game.name}?"), delete)


class RemoteResultsTable(GameDataTableBase):
    BINDINGS = [Binding("q", "sort_by_name", show=False), ("e", "edit_completion", "Add/edit")]
