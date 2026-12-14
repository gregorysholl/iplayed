from datetime import datetime

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.validation import Integer
from textual.widget import Widget
from textual.widgets import Input, Static


class DatePicker(Widget):
    DEFAULT_CSS = """
    DatePicker Horizontal { height: auto; max-width: 45; }
    DatePicker Input { width: 1fr; }
    """

    def __init__(self, title: str, default_date: datetime | None, id: str = "date_picker") -> None:
        super().__init__(id=id)
        self.title = title
        self.default_date = default_date
        self.styles.height = "auto"

    def compose(self) -> ComposeResult:
        if self.default_date is None:
            day, month, year = "", "", ""
        else:
            day = str(self.default_date.day)
            month = str(self.default_date.month)
            year = str(self.default_date.year)
        yield Static(self.title)
        with Horizontal():
            for name, value, low, high in [
                ("Day", day, 1, 31),
                ("Month", month, 1, 12),
                ("Year", year, 1991, 2080),
            ]:
                validator = Integer(
                    minimum=low, maximum=high, failure_description=f"{name} must be {low}–{high}"
                )
                yield Input(
                    placeholder=name, id=name.lower(), value=value, type="integer", valid_empty=True,
                    validators=[validator],
                )

    def error(self) -> tuple[Input, str] | None:
        fields = list(self.query(Input))
        if not any(field.value for field in fields):
            return None
        for field in fields:
            if not field.value:
                return field, "Enter a full date or clear all three fields."
            result = field.validate(field.value)
            if result and not result.is_valid:
                return field, result.failure_descriptions[0]
        if self.value is None:
            return fields[0], "That date does not exist."
        return None

    @property
    def value(self) -> datetime | None:
        day_input = self.query_one("#day", Input)
        month_input = self.query_one("#month", Input)
        year_input = self.query_one("#year", Input)

        try:
            day = int(day_input.value)
            month = int(month_input.value)
            year = int(year_input.value)
            return datetime(year, month, day)
        except ValueError:
            return None
