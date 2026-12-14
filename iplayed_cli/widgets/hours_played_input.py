import asyncio

from howlongtobeatpy import HowLongToBeat
from textual import work
from textual.containers import Horizontal
from textual.validation import Number
from textual.widget import Widget
from textual.widgets import Button, Input, Static


class HoursPlayedInput(Widget):
    DEFAULT_CSS = """
    HoursPlayedInput Horizontal { height: auto; max-width: 40; }
    HoursPlayedInput Input { width: 1fr; }
    HoursPlayedInput Button { min-width: 14; }
    """

    def __init__(
        self,
        id="hours_played",
        default: float | None = 0,
        title="🎮 Hours Played",
        game_name: str | None = None,
        **kwargs,
    ):
        super().__init__(id=id, **kwargs)
        self.default = default
        self.title = title
        self.styles.height = "auto"
        self.game_name = game_name

    def compose(self):
        yield Static(self.title)
        input_field = Input(
            value=str(self.default) if self.default is not None else "",
            id=f"{self.id}-input",
            type="number",
            valid_empty=True,
            validators=[
                Number(minimum=0, maximum=9999, failure_description="Hours played must be between 0 and 9999"),
            ],
        )
        yield Horizontal(input_field, Button("From HLTB", id="default_hours", disabled=not self.game_name))

    @property
    def value(self) -> float:
        try:
            return float(self.query_one(Input).value)
        except ValueError:
            return 0.0

    def on_button_pressed(self, event: Button.Pressed) -> None:
        event.stop()
        if self.game_name and not event.button.disabled:
            event.button.disabled = True
            event.button.label = "Searching…"
            field = self.query_one(Input)
            field.focus()
            self.lookup(event.button, field, field.value)

    @work
    async def lookup(self, button, field, original):
        try:
            results = await asyncio.to_thread(lambda: HowLongToBeat().search(self.game_name))
            if not results:
                self.notify("No HLTB match found.", severity="warning")
            elif field.value == original:
                field.value = str(max(results, key=lambda game: game.similarity).main_story)
        except Exception:
            self.notify("HLTB lookup failed. Enter hours manually or retry.", severity="error")
        finally:
            button.disabled = False
            button.label = "From HLTB"
