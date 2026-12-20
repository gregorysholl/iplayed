from datetime import date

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

    def __init__(
        self, title: str, default_date: date | str | None, id: str = "date_picker",
        *, required: bool = True, prefix: str = "", allow_partial: bool = False,
    ) -> None:
        super().__init__(id=id)
        self.title = title
        self.default_date = default_date
        self.required = required
        self.allow_partial = allow_partial
        self.prefix = prefix
        self.styles.height = "auto"

    def compose(self) -> ComposeResult:
        parts = str(self.default_date).split("-") if self.default_date else []
        year, month, day = [str(int(part)) for part in parts] + [""] * (3 - len(parts))
        yield Static(self.title)
        with Horizontal():
            for name, value, low, high in [
                ("Day", day, 1, 31),
                ("Month", month, 1, 12),
                ("Year", year, 1970, date.today().year),
            ]:
                validator = Integer(
                    minimum=low, maximum=high, failure_description=f"{name} must be {low}–{high}"
                )
                yield Input(
                    placeholder=name, id=self.prefix + name.lower(), value=value, type="integer", valid_empty=True,
                    validators=[validator],
                )

    def error(self) -> tuple[Input, str] | None:
        fields = list(self.query(Input))
        if not self.required and not any(field.value for field in fields):
            return None
        if self.allow_partial:
            day, month, year = fields
            if not year.value:
                return year, "Enter a year."
            if day.value and not month.value:
                return month, "Enter a month or clear the day."
            fields = [field for field in fields if field.value]
        for field in fields:
            if not field.value:
                return field, "Enter a full date." if self.required else "Enter a full date or clear all three fields."
            result = field.validate(field.value)
            if result and not result.is_valid:
                return field, result.failure_descriptions[0]
        if self.value is None:
            return fields[0], "That date does not exist."
        return None

    @property
    def value(self) -> date | str | None:
        day_input = self.query_one(f"#{self.prefix}day", Input)
        month_input = self.query_one(f"#{self.prefix}month", Input)
        year_input = self.query_one(f"#{self.prefix}year", Input)

        try:
            year = int(year_input.value)
            if self.allow_partial and not day_input.value:
                if not month_input.value:
                    return str(year)
                return date(year, int(month_input.value), 1).isoformat()[:7]
            return date(year, int(month_input.value), int(day_input.value))
        except ValueError:
            return None
