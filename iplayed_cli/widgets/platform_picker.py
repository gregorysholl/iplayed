from rich.text import Text
from textual.widget import Widget
from textual.widgets import SelectionList, Static


# IGDB platform IDs in preferred picker order.
PLATFORM_ORDER = (
    6, 13, 3,  # Windows, DOS, Linux
    7, 8, 9, 48, 167, 38, 46,  # PlayStation 1–5, PSP, Vita
    58, 19, 306,  # Super Famicom, SNES, Satellaview
    4, 21, 5, 41, 130, 508,  # N64, GameCube, Wii, Wii U, Switch 1–2
    33, 22, 24, 137, 37,  # Game Boy, Color, Advance, New 3DS, 3DS
    11, 12, 49, 169,  # Xbox, 360, One, Series X|S
    29, 32, 23, 52,  # Mega Drive, Saturn, Dreamcast, Arcade
    34, 39, 74, 55,  # Android, iOS, Windows Phone, Legacy Mobile
    82, 14, 386, 42,  # Web, Mac, Meta Quest 2, N-Gage
    163, 390, 170, 384, 385,  # SteamVR, PS VR2, Stadia, Oculus Quest, Oculus Rift
)
PLATFORM_RANK = {platform_id: rank for rank, platform_id in enumerate(PLATFORM_ORDER)}


def platform_sort_key(platform):
    return PLATFORM_RANK.get(platform.id, len(PLATFORM_ORDER)), platform.name.casefold()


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
