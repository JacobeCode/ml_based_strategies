import pytest

from ml_based_strategies.main import DEFAULT_STYLE, DEFAULT_WORLD
from ml_based_strategies.viz.schema import load_style
from ml_based_strategies.viz.world_map import save_snapshot, world_figure
from ml_based_strategies.world.loader import load_world


def test_world_figure_has_every_location():
    # create test world and style, then generate the figure
    wrld = load_world(DEFAULT_WORLD)
    style = load_style(DEFAULT_STYLE)
    fig = world_figure(wrld, style)

    # 0 - edges, 1 - edge hover midpoints, 2+ - nodes
    node_traces_tup = fig.data[2:]

    # each location should be represented in one of the node traces
    assert sum(len(trace.x) for trace in node_traces_tup) == len(wrld.locations_dict)
    assert {trace.name for trace in node_traces_tup} == {"Gang", "Order", "Lancers", "Unclaimed"}

    # unclaimed nodes should be neutral color
    unclaimed = next(trace for trace in node_traces_tup if trace.name == "Unclaimed")
    assert unclaimed.marker.color == style.neutral

    # One cost-hover midpoint per undirected path.
    assert len(fig.data[1].x) == sum(len(n) for n in wrld.adjacency_dict.values()) // 2
    assert len(fig.data[1].text) == len(fig.data[1].x)


def test_save_snapshot_writes_html(tmp_path):
    out = save_snapshot(load_world(DEFAULT_WORLD), load_style(DEFAULT_STYLE), tmp_path / "sub" / "wrld.html")
    assert "plotly" in out.read_text()


def test_style_rejects_unknown_key(tmp_path):
    pth = tmp_path / "totally_other_path.toml"
    pth.write_text('neutral = "#999"\nnuetral_size = 3\n')
    with pytest.raises(ValueError, match="Extra inputs"):
        load_style(pth)
