import shutil
from pathlib import Path

import pytest

from ml_based_strategies.main import DEFAULT_WORLD
from ml_based_strategies.world.loader import load_world

# Minimal valid world (factions a/b/c, locations x/y, one x-y path, no threats.toml); invalid cases append to a copy.
TEST_BASE_WORLD = Path(__file__).parents[1] / "data" / "base_world"
TEST_INVALID_WORLD = Path(__file__).parents[1] / "data" / "invalid_world"
TEST_INVALID_THREAT = (TEST_INVALID_WORLD / "threat.toml").read_text()
TEST_INVALID_LOCATION = (TEST_INVALID_WORLD / "location.toml").read_text()


def test_sample_world_loads():
    world = load_world(DEFAULT_WORLD)

    assert len(world.locations_dict) == 9
    assert world.neighbors("lab") == {"outpost": 3, "factory": 4, "core": 3}
    assert world.neighbors("factory")["lab"] == 4  # paths are undirected
    assert [threat.id for threat in world.threats_at("lab")] == ["lab_monsters"]
    assert world.threats_at("village") == []


def test_can_enter_masks_kind_and_protection():
    world = load_world(TEST_BASE_WORLD)  # no threats.toml: the file is optional

    assert world.threats_dict == {}
    assert world.can_enter("a", "y")
    assert not world.can_enter("a", "x")  # owner, but "base" kind not allowed
    assert not world.can_enter("b", "x")  # listed by id, but protected and not owner
    assert world.can_enter("c", "y")  # by id alone: "field" is not in its kinds


def test_missing_required_file_rejected(tmp_path):
    shutil.copy(TEST_BASE_WORLD / "factions.toml", tmp_path)
    with pytest.raises(FileNotFoundError, match="locations.toml"):
        load_world(tmp_path)


# helpers for creating invalid worlds by appending to a copy of TEST_BASE_WORLD
# TODO: consider moving these to a shared test utility module, since they are also used in test_world.py
# -----------------------------------------------------------------------------


def path_toml(a, b, cost):
    return f'\n[[paths]]\na = "{a}"\nb = "{b}"\ncost = {cost}\n'


def faction_toml(faction_id, extra_line=""):
    return f'\n[[factions]]\nid = "{faction_id}"\nname = "{faction_id.upper()}"\ncolor = "#111"\n{extra_line}\n'


def threat_toml(loc, kind, level):
    return TEST_INVALID_THREAT.format(loc=loc, kind=kind, level=level)


def assert_rejected(tmp_path, file, extra, match):
    """
    Copy the base world, append `extra` to `<file>.toml`, and expect load_world to fail with `match`.
    """
    shutil.copytree(TEST_BASE_WORLD, tmp_path, dirs_exist_ok=True)
    with open(tmp_path / f"{file}.toml", "a") as toml_file:  # "a" also creates threats.toml
        toml_file.write(extra)
    with pytest.raises(ValueError, match=match):
        load_world(tmp_path)


# -----------------------------------------------------------------------------


# TODO: tests are refactored to the cleanest possible form, but are potential subjects to change
@pytest.mark.parametrize(
    "extra, match",
    [
        pytest.param(path_toml("x", "nope", 1), "unknown location", id="unknown-location"),
        pytest.param(path_toml("x", "y", 0), "greater than 0", id="zero-cost"),
        pytest.param(path_toml("x", "y", 1.5), "valid integer", id="float-cost"),
        pytest.param(path_toml("x", "x", 1), "self-loop", id="self-loop"),
        pytest.param("\n[[paths]]\n", "Field required", id="missing-fields"),
        pytest.param(
            threat_toml("y", "trap", 1), r"paths\.toml: unexpected tables \['threats'\]", id="threats-table-in-paths"
        ),
    ],
)
def test_invalid_paths_rejected(tmp_path, extra, match):
    assert_rejected(tmp_path, "paths", extra, match)


@pytest.mark.parametrize(
    "extra, match",
    [
        pytest.param(TEST_INVALID_LOCATION + "protectd = true\n", "Extra inputs", id="typo-field"),
        pytest.param(TEST_INVALID_LOCATION.replace('"z"', '"x"'), "duplicate location", id="duplicate-id"),
        pytest.param(TEST_INVALID_LOCATION + 'owner = "ghost"\n', "unknown owner", id="unknown-owner"),
        pytest.param(TEST_INVALID_LOCATION, "disconnected", id="disconnected"),
        pytest.param(TEST_INVALID_LOCATION.replace('name = "Z"\n', ""), "Field required", id="missing-name"),
    ],
)
def test_invalid_locations_rejected(tmp_path, extra, match):
    assert_rejected(tmp_path, "locations", extra, match)


@pytest.mark.parametrize(
    "extra, match",
    [
        pytest.param(faction_toml("a"), "duplicate faction", id="duplicate-id"),
        pytest.param(
            faction_toml("d", 'allowed_kinds = ["feild"]'), r"unknown location kinds \['feild'\]", id="unknown-kind"
        ),
        pytest.param(faction_toml("d", 'allowed_ids = ["nope"]'), r"unknown location ids \['nope'\]", id="unknown-id"),
    ],
)
def test_invalid_factions_rejected(tmp_path, extra, match):
    assert_rejected(tmp_path, "factions", extra, match)


@pytest.mark.parametrize(
    "extra, match",
    [
        pytest.param(threat_toml("nope", "anomaly", 1), "unknown location 'nope'", id="unknown-location"),
        pytest.param(threat_toml("y", "zombies", 1), "anomaly", id="unknown-kind"),
        pytest.param(threat_toml("y", "trap", 6), "less than or equal to 5", id="level-too-high"),
        pytest.param(
            threat_toml("y", "monsters", 1) + threat_toml("x", "trap", 2), "duplicate threat", id="duplicate-id"
        ),
    ],
)
def test_invalid_threats_rejected(tmp_path, extra, match):
    assert_rejected(tmp_path, "threats", extra, match)
