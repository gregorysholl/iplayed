from textual.widget import Widget
from textual.widgets import Input, Static


class TextInput(Widget):
    def __init__(self, default: str, id="text_input", title="", **kwargs):
        super().__init__(id=id, **kwargs)
        self.default = default
        self.title = title
        self.styles.height = "auto"

    def compose(self):
        yield Static(self.title)
        yield Input(
            value=self.default,
            id=f"{self.id}-input",
            type="text",
        )

    @property
    def value(self) -> str:
        return self.query_one(Input).value.strip()
