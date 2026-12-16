from textual.containers import Horizontal
from textual.events import Click, Key
from textual.message import Message
from textual.widget import Widget
from textual.widgets import Static


class StarRating(Widget, can_focus=True):
    class RatingSelected(Message):
        def __init__(self, rating: int | None):
            super().__init__()
            self.rating = rating

    DEFAULT_CSS = """
    StarRating { height: auto; }
    StarRating Horizontal { height: 3; border: tall $panel; }
    StarRating:focus Horizontal { border: tall $accent; }
    StarRating .star { width: 1fr; text-align: center; color: $text-muted; }
    StarRating .selected { color: $warning; }
    StarRating .hovered { text-style: bold; color: $accent; }
    StarRating .star:hover { background: $boost; }
    StarRating #score { width: 7; }
    """

    def __init__(self, title: str, rating: int | None, max_stars: int = 10, id: str = "star_rating"):
        super().__init__(id=id)
        self.title = title
        self.max_stars = max_stars
        self.rating = rating
        self.cursor_index = rating or 0

    def compose(self):
        yield Static(self.title)
        with Horizontal():
            for i in range(1, self.max_stars + 1):
                yield Static("☆", id=f"star-{i}", classes="star")
            yield Static(id="score")

    def update_stars(self):
        for i, star in enumerate(self.query(".star"), start=1):
            star.set_class(i <= (self.rating or 0), "selected")
            star.set_class(self.has_focus and i <= self.cursor_index, "hovered")
            star.update("★" if i <= self.cursor_index else "☆")
        score = f"{self.cursor_index}/{self.max_stars}" if self.cursor_index else "Unrated"
        self.query_one("#score", Static).update(score)

    on_mount = on_focus = on_blur = update_stars

    def on_key(self, event: Key):
        if event.key == "left":
            self.cursor_index = max(0, self.cursor_index - 1)
        elif event.key == "right":
            self.cursor_index = min(self.max_stars, self.cursor_index + 1)
        elif event.key in ("space", "enter"):
            self.confirm()
        else:
            return
        event.stop()
        self.update_stars()

    def on_click(self, event: Click):
        if event.widget.has_class("star"):
            self.focus()
            self.cursor_index = int(event.widget.id.split("-")[-1])
            self.confirm()
            self.update_stars()

    def confirm(self):
        self.rating = self.value
        self.post_message(self.RatingSelected(self.rating))

    @property
    def value(self) -> int | None:
        return self.cursor_index or None
