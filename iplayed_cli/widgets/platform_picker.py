from rich.text import Text
from textual.widget import Widget
from textual.widgets import SelectionList, Static


class CheckboxInput(Widget):
    def __init__(self, title: str, options, selected_options, id="platforms"):
        super().__init__(id=id)
        self.title = title
        self.options = options  # need to have attr id and name
        self.selected_options = selected_options  # need to have attr id at mininum
        self.styles.height = "auto"

    def is_selected(self, option) -> bool:
        option_ids = [opt.id for opt in self.selected_options]
        return option.id in option_ids

    def compose(self):
        yield Static(self.title)
        selection_list = SelectionList[str](
            *[(Text(option.name), option.name, self.is_selected(option)) for option in self.options],
            id=f"{self.id}-list",
            disabled=not self.options,
        )
        selection_list.styles.height = min(7, max(3, len(self.options) + 2))
        yield selection_list

    @property
    def selected(self):
        return self.query_one(SelectionList).selected
