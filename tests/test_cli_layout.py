"""Exercise the actual application stylesheet, screen stack and keyboard dispatch."""

import threading
from unittest.mock import AsyncMock, Mock

import pytest
from textual.widgets import Button, Input, Static

import app
from data_schema import BaseIGDBPlatform, BaseIGDBReference
from screens import completions_screen, data_entry_screen, deploy_prompt_screen, generation_screen
from screens.data_entry_screen import DataEntryScreen
from screens.deploy_prompt_screen import DeployPromptScreen
from widgets import game_data_table, hours_played_input


@pytest.fixture
def cli(monkeypatch, completions_db):
    monkeypatch.setattr(app, "has_pending_deploy", lambda: False)
    for module in (completions_screen, data_entry_screen, game_data_table, generation_screen):
        monkeypatch.setattr(module, "completions_db", completions_db)
    return app.IPlayedCLI()


def assert_visible(cli, widget):
    """Hit-test corners to detect clipping by parents, scroll views and docked siblings."""
    x, y, width, height = widget.region
    assert width > 0 and height > 0
    for col in (x, x + width - 1):
        for row in (y, y + height - 1):
            assert cli.get_widget_at(col, row)[0] is widget


async def test_field_list_tracks_focus_and_omits_unavailable_fields(cli, data_entry_factory):
    async with cli.run_test(size=(90, 24)) as pilot:
        await cli.push_screen(DataEntryScreen(data_entry_factory()))
        await pilot.pause()
        sidebar = cli.screen.query_one("#field-list")
        labels = list(sidebar.query(Static))
        assert [label.content for label in labels] == [
            "Hours played (H)", "Rating (R)", "Details (D)", "Completion date (C)", "Release date (Y)", "Review (V)",
        ]
        title = cli.screen.query_one("#game-title")
        assert labels[0].region.x == title.content_region.x
        assert labels[0].region.y == title.region.bottom + 1
        assert labels[0].styles.color == title.styles.color
        assert list(sidebar.query(".active")) == [labels[0]]
        await pilot.press("tab")
        assert list(sidebar.query(".active")) == [labels[0]]
        await pilot.press("tab")
        assert list(sidebar.query(".active")) == [labels[1]]
        await pilot.press("y", "tab")
        assert list(sidebar.query(".active")) == [labels[4]]
        await pilot.press("tab", "tab")
        assert list(sidebar.query(".active")) == [labels[5]]
        await pilot.press("tab")
        assert not sidebar.query(".active")
        await pilot.click(labels[5])
        assert cli.focused.id == "review"
        assert_visible(cli, cli.focused)
        await pilot.click(labels[0])
        assert cli.focused.id == "hours_played-input"
        assert_visible(cli, cli.focused)
        assert list(sidebar.query(".active")) == [labels[0]]


async def test_live_resize_and_keyboard_navigation(cli, data_entry_factory):
    entry = data_entry_factory(
        name="[Game] " * 40,
        game_kwargs={
            "platforms": [BaseIGDBPlatform(_id=1, name="PC")],
            "dlcs": [BaseIGDBReference(_id=i, name=f"DLC {i}") for i in range(50)],
        },
    )
    async with cli.run_test(size=(40, 15)) as pilot:
        for button in cli.screen.query(Button):
            assert_visible(cli, button)
        await cli.push_screen(DataEntryScreen(entry))
        await pilot.pause()
        assert cli.focused.id == "hours_played-input"
        await pilot.press("tab")
        assert cli.focused.id == "default_hours"
        assert_visible(cli, cli.focused)
        await pilot.press("tab")
        assert cli.focused.id == "rating"
        await pilot.pause(0.3)
        await pilot.click("#star-7")
        assert cli.screen.query_one("#rating").value == 7
        await pilot.press("r", "tab")
        assert cli.focused.id == "dlcs-list"
        await pilot.press("end", "space")
        assert cli.focused.selected == ["DLC 49"]
        await pilot.press("tab")
        assert cli.focused.id == "details-list"
        await pilot.press("tab")
        assert cli.focused.id == "platforms-list"
        assert cli.focused.selected == ["PC"]
        await pilot.press("tab")
        assert cli.focused.id == "day"
        await pilot.press("tab", "tab", "tab")
        assert cli.focused.id == "release-day"
        await pilot.press("tab", "tab", "tab", *"pdlcrhyv")
        for size in [(80, 24), (120, 40), (160, 50), (48, 16), (40, 15)]:
            await pilot.resize_terminal(*size)
            await pilot.pause()
            assert cli.focused.id == "review"
            assert cli.focused.text == "pdlcrhyv"
            assert_visible(cli, cli.focused)
            for button in cli.screen.query("#actions Button"):
                assert button.region.height == 3
                assert_visible(cli, button)
        await pilot.click("#cancel")
        assert cli.focused.id == "completions"


async def test_save_validates_and_preserves_favorite(cli, data_entry_factory, completions_db, monkeypatch):
    save = Mock()
    monkeypatch.setattr(completions_db, "add_or_update_completion", save)
    entry = data_entry_factory(completion_kwargs={"is_favorite": True, "rating": 7})
    async with cli.run_test(size=(40, 15)) as pilot:
        await cli.push_screen(DataEntryScreen(entry))
        screen = cli.screen
        screen.query_one("#day", Input).value = "31"
        screen.query_one("#month", Input).value = "2"
        screen.query_one("#hours_played-input", Input).value = "-1"
        await pilot.press("ctrl+s")
        assert cli.focused.id == "hours_played-input"
        save.assert_not_called()
        cli.focused.value = "2.5"
        await pilot.press("ctrl+s")
        assert cli.focused.id == "day"
        assert "date" in str(screen.query_one("#error", Static).content)
        cli.focused.value = "28"
        await pilot.press("ctrl+s")
        saved = save.call_args.args[0].completion
        assert saved.is_favorite and saved.rating == 7 and saved.hours_played == 2.5


async def test_table_round_trip_and_delete(cli, data_entry_factory, completions_db):
    completions_db.completions = [data_entry_factory(i, name=f"Game {i}") for i in range(3)]
    async with cli.run_test() as pilot:
        await pilot.press("1", "down", "enter", "tab", "v", "a", "enter", "b", "ctrl+s")
        table = cli.screen.local
        assert cli.focused is table.table
        assert table.get_selected_entry().completion.review == "a\nb"
        assert table.table.cursor_row == 1
        await pilot.press("x", "escape")
        assert len(table.data) == 3
        await pilot.press("x")
        await pilot.click("#confirm-delete")
        await pilot.pause()
        assert [row.game.id for row in table.data] == [0, 2]
        assert table.table.cursor_row == 1


async def test_search_states_and_remote_focus(cli, data_entry_factory, monkeypatch):
    search = AsyncMock(side_effect=[RuntimeError(), [], [data_entry_factory().game]])
    monkeypatch.setattr(completions_screen, "search_igdb_game", search)
    async with cli.run_test(size=(40, 15)) as pilot:
        await pilot.press("1", "e", "x", "f", "g", "enter")
        remote = cli.screen.remote
        assert "failed" in str(remote.query_one(Static).content)
        await pilot.press("g")
        assert "No IGDB" in str(remote.query_one(Static).content)
        await pilot.press("g")
        assert cli.focused is remote.table
        assert remote.table.row_count == 1
        await pilot.press("enter")
        assert isinstance(cli.screen, DataEntryScreen)
        assert not cli.screen.query("#delete")
        await pilot.press("escape", "escape")
        assert cli.focused is cli.screen.local.table


async def test_split_search_has_room_for_rows(cli, data_entry_factory, completions_db, monkeypatch):
    entry = data_entry_factory(game_kwargs={"platforms": [BaseIGDBPlatform(_id=1, name="Long name " * 10)]})
    completions_db.completions = [entry]
    monkeypatch.setattr(completions_screen, "search_igdb_game", AsyncMock(return_value=[entry.game]))
    async with cli.run_test(size=(40, 15)) as pilot:
        await pilot.press("1", "f", "t", "enter", "g")
        for size in [(40, 15), (120, 40)]:
            await pilot.resize_terminal(*size)
            await pilot.pause()
            local, remote = cli.screen.local.table, cli.screen.remote.table
            assert cli.focused is remote
            assert (local.region.y == remote.region.y) == (size[0] == 120)
            for table in (local, remote):
                assert table.scrollable_content_region.height > table.header_height
                assert table.row_count == 1


async def test_deploy_layout_and_failure(cli, monkeypatch):
    deploy = Mock(side_effect=RuntimeError("offline"))
    monkeypatch.setattr(deploy_prompt_screen, "deploy_completions", deploy)
    async with cli.run_test(size=(40, 15)) as pilot:
        await cli.push_screen(DeployPromptScreen())
        await pilot.pause()
        assert cli.focused.id == "deploy-message"
        for button in cli.screen.query(Button):
            assert_visible(cli, button)
        await pilot.press("enter")
        deploy.assert_not_called()
        await pilot.press("a", "enter")
        await cli.workers.wait_for_complete()
        assert "offline" in str(cli.screen.query_one("#deploy-status").content)
        assert not cli.focused.disabled


async def test_generation_busy_and_error_recovery(cli, completions_db, monkeypatch):
    release = threading.Event()

    def generate(progress):
        progress(1, 2, "Game")
        release.wait(timeout=3)
        raise OSError("disk full")

    monkeypatch.setattr(completions_db, "generate_markdown_files", generate)
    async with cli.run_test(size=(40, 15)) as pilot:
        await pilot.press("3", "1")
        try:
            assert all(button.disabled for button in cli.screen.query(Button))
            await pilot.press("escape")
            assert cli.screen.busy
        finally:
            release.set()
        await cli.workers.wait_for_complete()
        await pilot.pause()
        assert "disk full" in str(cli.screen.query_one("#status").content)
        assert cli.focused.id == "markdown"


async def test_slow_hours_lookup_respects_manual_edits(cli, data_entry_factory, monkeypatch):
    release = threading.Event()

    def lookup(name):
        release.wait(timeout=3)
        return [Mock(similarity=1, main_story=99)]

    client = Mock()
    client.search.side_effect = lookup
    monkeypatch.setattr(hours_played_input, "HowLongToBeat", lambda: client)
    async with cli.run_test(size=(40, 15)) as pilot:
        await cli.push_screen(DataEntryScreen(data_entry_factory()))
        await pilot.press("h")
        await pilot.pause(0.3)
        button = cli.screen.query_one("#default_hours", Button)
        try:
            await pilot.click(button)
            assert button.disabled
            assert cli.focused.id == "hours_played-input"
            await pilot.press("2", "5")
        finally:
            release.set()
        await cli.workers.wait_for_complete()
        assert cli.focused.value == "25"
        assert not button.disabled
