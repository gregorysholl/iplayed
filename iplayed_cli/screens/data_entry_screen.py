from typing import NamedTuple

from data_schema import DataEntry
from file_persistence import completions_db
from screens.confirm_screen import ConfirmScreen
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Input, SelectionList, Static, TextArea
from widgets.date_picker import DatePicker
from widgets.hours_played_input import HoursPlayedInput
from widgets.platform_picker import CheckboxInput
from widgets.star_rating_bar import StarRating


class CheckboxOption(NamedTuple):
    id: int
    name: str
    store_field: str


DETAILS = [
    CheckboxOption(1, "All achievements unlocked", "all_achievements_unlocked"),
]
SHORTCUTS = {
    "p": "platforms-list", "d": "details-list", "l": "dlcs-list", "t": "day",
    "y": "release-day", "r": "rating", "h": "hours_played-input",
}


class DataEntryScreen(Screen):
    AUTO_FOCUS = ""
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

    def compose(self):
        game, completion = self.data.game, self.data.completion
        yield Header()
        yield Static(game.name, markup=False, id="game-title")
        with VerticalScroll(id="form", can_focus=False):
            with Vertical(id="fields"):
                if game.platforms:
                    yield CheckboxInput("Platforms (P)", game.platforms, completion.played_platforms)
                selected = [opt for opt in DETAILS if getattr(completion, opt.store_field)]
                yield CheckboxInput("Details (D)", DETAILS, selected, id="details")
                if game.dlcs:
                    yield CheckboxInput("Additional content (L)", game.dlcs, completion.played_dlcs, id="dlcs")
                yield DatePicker(
                    "Release date (Y) · DD / MM / YYYY", game.released_at,
                    id="release_date", required=False, prefix="release-",
                )
                yield DatePicker("Completion date (T) · DD / MM / YYYY", completion.completed_at, id="completion_date")
                yield StarRating("Rating (R) · ← / → or click", completion.rating, id="rating")
                review = TextArea(completion.review or "", id="review")
                review.border_title = "Review"
                yield review
                yield HoursPlayedInput(default=completion.hours_played, game_name=game.name, title="Hours played (H)")
        yield Static("", id="error", markup=False)
        with Horizontal(id="actions"):
            yield Button("Save", id="save", variant="primary")
            yield Button("Cancel", id="cancel")
            if self.existing:
                yield Button("Delete", id="delete", variant="error")
        yield Footer(show_command_palette=False)

    def on_mount(self):
        self.query_one(SelectionList).focus(scroll_visible=False)

    def on_resize(self, event):
        self.call_after_refresh(self.reveal_field)

    def on_descendant_focus(self, event):
        self.call_after_refresh(self.reveal_field)

    def reveal_field(self):
        """Keep the label with its control, including after a terminal resize."""
        target = self.focused
        if isinstance(target, (Input, SelectionList)):
            target = target.parent
        if isinstance(target, Horizontal) and target.id != "actions":
            target = target.parent
        if target and self.query_one("#form") in target.ancestors:
            self.scroll_to_widget(target, animate=False, immediate=True)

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
        error = release.error() or completion.error()
        result = field.validate(field.value)
        if not error and result and not result.is_valid:
            error = field, result.failure_descriptions[0]
        if error:
            invalid, message = error
            self.query_one("#error", Static).update(message)
            invalid.focus()
            return

        details = self.query_one("#details", CheckboxInput).selected
        changes = {
            **{opt.store_field: opt.name in details for opt in DETAILS},
            "review": self.query_one("#review", TextArea).text.strip() or None,
            "completed_at": completion.value,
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
