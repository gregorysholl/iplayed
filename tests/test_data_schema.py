"""Unit tests for the pydantic models in iplayed_cli/data_schema.py."""

import json
from datetime import date
from pathlib import Path

import pytest

from data_schema import (
    BaseIGDBAsset,
    BaseIGDBGame,
    BaseIGDBNamedEntity,
    BaseIGDBPlatform,
    BaseIGDBReference,
    BaseIGDBReleaseData,
    DataEntry,
    PersonalCompletion,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
COMPLETIONS_JSON = REPO_ROOT / "iplayed_cli" / "data" / "completions.json"


def make_game(**kwargs) -> BaseIGDBGame:
    defaults = {
        "_id": 1,
        "slug": "test-game",
        "name": "Test Game",
        "game_type": 0,
        "url": "https://www.igdb.com/games/test-game",
    }
    defaults.update(kwargs)
    return BaseIGDBGame(**defaults)


def make_asset(image_id: str = "co22hf") -> BaseIGDBAsset:
    return BaseIGDBAsset(id=1, image_id=image_id, url=f"//images.igdb.com/igdb/image/upload/t_thumb/{image_id}.jpg")


class TestIdAliasPopulation:
    @pytest.mark.parametrize(
        "model,extra",
        [
            (BaseIGDBPlatform, {"name": "PC"}),
            (BaseIGDBGame, {"slug": "s", "name": "n", "game_type": 0, "url": "u"}),
            (BaseIGDBReference, {"name": "r"}),
            (BaseIGDBNamedEntity, {"name": "n", "slug": "s", "url": "u", "updated_at": 1, "created_at": 1}),
            (BaseIGDBReleaseData, {"platform": 6, "date": 1700000000, "human": "Nov 2023"}),
        ],
    )
    def test_id_populated_from_underscore_id_alias(self, model, extra):
        obj = model(_id=42, **extra)
        assert obj.id == 42

    @pytest.mark.parametrize(
        "model,extra",
        [
            (BaseIGDBPlatform, {"name": "PC"}),
            (BaseIGDBGame, {"slug": "s", "name": "n", "game_type": 0, "url": "u"}),
            (BaseIGDBReference, {"name": "r"}),
            (BaseIGDBNamedEntity, {"name": "n", "slug": "s", "url": "u", "updated_at": 1, "created_at": 1}),
            (BaseIGDBReleaseData, {"platform": 6, "date": 1700000000, "human": "Nov 2023"}),
        ],
    )
    def test_id_also_populated_by_field_name(self, model, extra):
        # populate_by_name = True, so the field name works too.
        obj = model(id=43, **extra)
        assert obj.id == 43

    def test_nested_alias_fields(self):
        release = BaseIGDBReleaseData(_id=7, platform=6, date=1700000000, human="Nov 2023")
        assert release.id == 7
        assert release.platform_id == 6
        platform = BaseIGDBPlatform(_id=6, name="PC", platform_logo={"id": 2, "image_id": "plim", "url": "//x"})
        assert platform.logo is not None
        assert platform.logo.image_id == "plim"


class TestBaseIGDBAsset:
    def test_sized_url_default_size_is_cover_big(self):
        asset = make_asset("co22hf")
        assert asset.sized_url() == "https://images.igdb.com/igdb/image/upload/t_cover_big/co22hf.jpg"

    def test_sized_url_custom_sizes(self):
        asset = make_asset("abc123")
        assert asset.sized_url("t_cover_small") == "https://images.igdb.com/igdb/image/upload/t_cover_small/abc123.jpg"
        assert (
            asset.sized_url("t_screenshot_huge")
            == "https://images.igdb.com/igdb/image/upload/t_screenshot_huge/abc123.jpg"
        )
        assert asset.sized_url("t_thumb") == "https://images.igdb.com/igdb/image/upload/t_thumb/abc123.jpg"

    def test_url_serializer_rewrites_to_cover_big(self):
        asset = make_asset("co22hf")
        expected = "https://images.igdb.com/igdb/image/upload/t_cover_big/co22hf.jpg"
        # The raw url field is replaced on serialization, in every mode.
        assert asset.model_dump()["url"] == expected
        assert asset.model_dump(mode="json")["url"] == expected
        assert json.loads(asset.model_dump_json())["url"] == expected


class TestPersonalCompletion:
    def test_played_platforms_names(self):
        completion = PersonalCompletion(
            played_platforms=[
                BaseIGDBReference(_id=6, name="PC (Microsoft Windows)"),
                BaseIGDBReference(_id=34, name="Android"),
            ]
        )
        assert completion.played_platforms_names == ["PC (Microsoft Windows)", "Android"]

    def test_played_platforms_names_empty_by_default(self):
        assert PersonalCompletion().played_platforms_names == []

    @pytest.mark.parametrize("rating", [0, -1, 11, 4.5, True, "8"])
    def test_invalid_personal_rating(self, rating):
        with pytest.raises(ValueError, match="rating"):
            PersonalCompletion(rating=rating)

    @pytest.mark.parametrize("value", [None, "", "0000", "2024-00", "2024-13", "2024--05", "2023-02-29", "2024-2"])
    def test_invalid_completion_date(self, value):
        with pytest.raises(ValueError, match="last_played_at"):
            PersonalCompletion(last_played_at=value)

    @pytest.mark.parametrize("value", ["2024", "2024-02", "2024-02-29"])
    def test_completion_date_preserves_precision(self, value):
        completion = PersonalCompletion(last_played_at=value)
        assert completion.model_dump(mode="json")["last_played_at"] == value

    def test_legacy_timestamp_keeps_local_day(self):
        completion = PersonalCompletion.model_validate({"last_played_at": "2024-01-01T00:15:00+09:00"})
        saved = completion.model_dump(mode="json")
        assert saved["last_played_at"] == "2024-01-01"
        assert "completion_date" not in saved


class TestDataEntry:
    @pytest.mark.parametrize("timestamp, expected", [
        (None, None), (0, date(1970, 1, 1)), (1708387200, date(2024, 2, 20)),
    ])
    def test_initial_release_date_from_igdb(self, timestamp, expected):
        entry = DataEntry.from_base_igdb_game(make_game(first_release_date=timestamp))
        assert entry.game.released_at == expected
        assert "released_at" not in entry.completion.model_dump()

    def test_explicitly_cleared_release_date_survives_reload(self):
        game = make_game(first_release_date=1708387200, released_at=None)
        assert BaseIGDBGame.model_validate_json(game.model_dump_json()).released_at is None

    def test_from_base_igdb_game_defaults(self):
        game = make_game()
        before = date.today()
        entry = DataEntry.from_base_igdb_game(game)
        after = date.today()

        assert entry.game is game
        assert entry.completion.rating is None
        assert entry.completion.hours_played is None
        assert entry.completion.played_platforms == []
        assert entry.completion.played_dlcs == []
        assert entry.completion.is_favorite is False
        assert before <= entry.completion.last_played_at <= after

    def test_selection_refs_filters_options_by_selected_names(self):
        entry = DataEntry.from_base_igdb_game(make_game())
        options = [
            BaseIGDBPlatform(_id=6, name="PC (Microsoft Windows)"),
            BaseIGDBPlatform(_id=34, name="Android"),
            BaseIGDBPlatform(_id=48, name="PlayStation 4"),
        ]
        refs = entry.selection_refs(options, ["Android", "PlayStation 4"])
        assert refs == [
            BaseIGDBReference(id=34, name="Android"),
            BaseIGDBReference(id=48, name="PlayStation 4"),
        ]

    def test_selection_refs_ignores_unknown_names_and_keeps_option_order(self):
        entry = DataEntry.from_base_igdb_game(make_game())
        options = [
            BaseIGDBReference(_id=2, name="B"),
            BaseIGDBReference(_id=1, name="A"),
        ]
        assert entry.selection_refs(options, ["A", "B", "ZZZ"]) == [
            BaseIGDBReference(id=2, name="B"),
            BaseIGDBReference(id=1, name="A"),
        ]
        assert entry.selection_refs(options, []) == []


class TestRealCompletionsData:
    def test_every_completions_json_entry_validates_and_round_trips(self):
        raw = json.loads(COMPLETIONS_JSON.read_text(encoding="utf-8"))

        entries = [DataEntry.model_validate(item) for item in raw]
        assert all(isinstance(entry, DataEntry) for entry in entries)

        for entry in entries:
            dumped = entry.model_dump(mode="json")
            revalidated = DataEntry.model_validate(dumped)
            assert revalidated.model_dump(mode="json") == dumped
