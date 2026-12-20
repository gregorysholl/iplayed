from typing import NamedTuple

from data_schema import DataEntry
from file_persistence import completions_db
from screens.confirm_screen import ConfirmScreen
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalGroup, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Input, Static, TextArea
from widgets.date_picker import DatePicker
from widgets.hours_played_input import HoursPlayedInput
from widgets.platform_picker import CheckboxInput, platform_sort_key
from widgets.star_rating_bar import StarRating


class CheckboxOption(NamedTuple):
    id: int
    name: str
    store_field: str


DETAILS = [
    CheckboxOption(1, "Complete", "is_complete"),
    CheckboxOption(2, "All achievements unlocked", "all_achievements_unlocked"),
]
SHORTCUTS = {
    "p": "platforms-list", "d": "details-list", "l": "dlcs-list", "c": "day",
    "y": "release-day", "r": "rating", "h": "hours_played-input", "v": "review",
}


class FieldLink(Static):
    def __init__(self, label: str, key: str):
        super().__init__(f"{label} ({key.upper()})")
        self.target = SHORTCUTS[key]

    def on_click(self):
        self.screen.query_one(f"#{self.target}").focus()


class DataEntryScreen(Screen):
    AUTO_FOCUS = "#hours_played-input"
    CSS_PATH = "data_entry.tcss"
    BINDINGS = [
        ("ctrl+s", "save_and_close", "Save"),
        ("escape", "cancel", "Cancel"),
        *[Binding(key, f"jump('{target}')", show=False) for key, target in SHORTCUTS.items()],
    ]

    def __init__(self, data: DataEntry, *, existing=True):
        super().__init__()
        self.data = data
        self.existing = existing

    def editor_fields(self):
        game, completion = self.data.game, self.data.completion
        yield FieldLink("Hours played", "h"), HoursPlayedInput(default=completion.hours_played, game_name=game.name, title="Hours played")
        yield FieldLink("Rating", "r"), StarRating("Rating · ← / → or click", completion.rating, id="rating")
        if game.dlcs:
            yield FieldLink("Additional content", "l"), CheckboxInput("Additional content", game.dlcs, completion.played_dlcs, id="dlcs")
        selected = [opt for opt in DETAILS if getattr(completion, opt.store_field)]
        yield FieldLink("Details", "d"), CheckboxInput("Details", DETAILS, selected, id="details")
        if game.platforms:
            platforms = sorted(game.platforms, key=platform_sort_key)
            selected_platforms = platforms if len(platforms) == 1 else completion.played_platforms
            yield FieldLink("Platforms", "p"), CheckboxInput("Platforms", platforms, selected_platforms)
        yield FieldLink("Last played", "c"), DatePicker(
            "Last played · DD / MM / YYYY (year required)", completion.last_played_at,
            id="completion_date", allow_partial=True,
        )
        yield FieldLink("Release date", "y"), DatePicker(
            "Release date · DD / MM / YYYY", game.released_at,
            id="release_date", required=False, prefix="release-",
        )
        yield FieldLink("Review", "v"), VerticalGroup(Static("Review"), TextArea(completion.review or "", id="review"))

    def compose(self):
        self.field_items = list(self.editor_fields())
        yield Header()
        yield Static(self.data.game.name, markup=False, id="game-title")
        with Horizontal(id="editor"):
            with VerticalScroll(id="field-list", can_focus=False):
                for label, _ in self.field_items:
                    yield label
            with VerticalScroll(id="form", can_focus=False):
                with Vertical(id="fields"):
                    for _, field in self.field_items:
                        yield field
        yield Static("", id="error", markup=False)
        with Horizontal(id="actions"):
            yield Button("Save", id="save", variant="primary")
            yield Button("Cancel", id="cancel")
            if self.existing:
                yield Button("Delete", id="delete", variant="error")
        yield Footer(show_command_palette=False)

    def on_resize(self, event):
        self.query_one("#field-list").display = event.size.width >= 64
        self.call_after_refresh(self.reveal_field)

    def on_descendant_focus(self, event):
        self.call_after_refresh(self.reveal_field)

    def reveal_field(self):
        """Keep the focused field and its sidebar label visible together."""
        sidebar = self.query_one("#field-list")
        for label, field in self.field_items:
            active = field.has_focus_within
            label.set_class(active, "active")
            if active:
                self.query_one("#form").scroll_to_widget(field, animate=False, immediate=True)
                if sidebar.display:
                    sidebar.scroll_to_widget(label, animate=False, immediate=True)

    def check_action(self, action, parameters):
        if action == "jump":
            return not isinstance(self.focused, (Input, TextArea)) and bool(self.query(f"#{parameters[0]}"))
        return True

    def action_jump(self, target):
        self.query_one(f"#{target}").focus()

    def action_cancel(self):
        self.dismiss()

    def on_button_pressed(self, event: Button.Pressed):
        if event.button.id == "save":
            self.action_save_and_close()
        elif event.button.id == "cancel":
            self.action_cancel()
        elif event.button.id == "delete":
            self.app.push_screen(ConfirmScreen(f"Delete completion for {self.data.game.name}?"), self.delete)

    def delete(self, confirmed):
        if confirmed:
            try:
                completions_db.delete_completion(self.data.game.id)
            except OSError as exc:
                self.notify(f"Delete failed: {exc}", severity="error")
            else:
                self.dismiss(self.data.game.id)

    def on_input_changed(self, event: Input.Changed):
        self.query_one("#error", Static).update("")

    def action_save_and_close(self):
        release = self.query_one("#release_date", DatePicker)
        completion = self.query_one("#completion_date", DatePicker)
        hours = self.query_one(HoursPlayedInput)
        field = hours.query_one(Input)
        result = field.validate(field.value)
        if result and not result.is_valid:
            error = field, result.failure_descriptions[0]
        else:
            error = completion.error() or release.error()
        if error:
            invalid, message = error
            self.query_one("#error", Static).update(message)
            invalid.focus()
            return

        details = self.query_one("#details", CheckboxInput).selected
        changes = {
            **{opt.store_field: opt.name in details for opt in DETAILS},
            "review": self.query_one("#review", TextArea).text.strip() or None,
            "last_played_at": completion.value,
            "hours_played": hours.value if field.value else None,
            "rating": self.query_one(StarRating).value,
        }
        for name in ("platforms", "dlcs"):
            options = getattr(self.data.game, name)
            if options:
                selected = self.query_one(f"#{name}", CheckboxInput).selected
                changes[f"played_{name}"] = self.data.selection_refs(options, selected)
        entry = DataEntry(
            game=self.data.game.model_copy(update={"released_at": release.value}),
            completion=self.data.completion.model_copy(update=changes),
        )
        try:
            completions_db.add_or_update_completion(entry)
        except OSError as exc:
            self.notify(f"Save failed: {exc}", severity="error")
        else:
            self.dismiss(entry)
