"""The pure parts of the map-documentary skill: web-mercator maths, the tile box of a scene, and lining a script up with a
recording. No network, no Pillow, no video tools."""

import importlib
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / ".claude" / "skills" / "map-documentary" / "scripts"
sys.path.insert(0, str(SCRIPTS))
tiles = importlib.import_module("tiles")
plan = importlib.import_module("plan")
build = importlib.import_module("build")


def words(text: str) -> list[dict]:
    return [{"w": w, "s": i * 0.4, "e": i * 0.4 + 0.3} for i, w in enumerate(text.split())]


def test_to_px_known_points():
    x, y = tiles.to_px(0.0, 0.0, 1)
    assert (round(x), round(y)) == (256, 256)                      # the centre of the world map at zoom 1
    x, y = tiles.to_px(0.0, -180.0, 3)
    assert round(x) == 0


def test_to_px_north_is_up():
    assert tiles.to_px(48.0, 2.0, 10)[1] < tiles.to_px(40.0, 2.0, 10)[1]


def test_metres_per_px_halves_each_zoom():
    assert abs(tiles.metres_per_px(0, 10) / tiles.metres_per_px(0, 11) - 2) < 1e-9
    assert abs(tiles.metres_per_px(0, 0) - 156543.03392) < 1e-6


def test_tile_box_covers_every_pin_and_the_flyover():
    sc = {"kind": "satellite", "lat": 41.89, "lon": 12.49, "zoom": 16, "to": {"lat": 41.90, "lon": 12.50},
          "pins": [{"lat": 41.88, "lon": 12.48}]}
    tx0, ty0, tx1, ty1 = tiles.tile_box(sc)
    for la, lo in tiles.points(sc):
        x, y = tiles.to_px(la, lo, 16)
        assert tx0 <= x // 256 <= tx1 and ty0 <= y // 256 <= ty1


def test_tile_box_stays_inside_the_world():
    tx0, ty0, tx1, ty1 = tiles.tile_box({"kind": "atlas", "lat": 84.0, "lon": -179.9, "zoom": 3})
    assert tx0 == 0 and ty0 == 0 and tx1 <= 7 and ty1 <= 7


def test_atlas_uses_the_street_provider_and_the_rest_satellite():
    assert tiles.provider({"kind": "atlas"})[0] == "atlas"
    assert tiles.provider({"kind": "number"})[0] == "sat"


def test_align_finds_each_line_even_when_the_take_differs():
    lines = ["Rome is old.", "The arena held fifty thousand people.", "Today it is a ruin."]
    heard = words("Rome is very old The arena held fifty thousand people Today it is a ruin")
    spans = plan.align(lines, heard)
    assert len(spans) == 3
    assert spans[0][0] == 0 and spans[-1][1] == len(heard) - 1
    assert all(a[1] + 1 == b[0] for a, b in zip(spans, spans[1:]))   # no gaps, no overlaps
    assert heard[spans[1][0]]["w"] == "The"
    assert heard[spans[2][0]]["w"] == "Today"


def test_align_starts_a_line_on_a_first_word_heard_differently():
    # whisper hears "Thirty-six" as two tokens and "And" as "An"; the line still starts on that word
    lines = ["The city was asleep.", "Thirty-six hours later they left.", "Nobody came back.",
             "And the arch went up."]
    heard = words("The city was asleep. Thirty -six hours later they left. Nobody came back. An the arch went up.")
    spans = plan.align(lines, heard)
    assert [heard[a]["w"] for a, _ in spans] == ["The", "Thirty", "Nobody", "An"]


def test_align_merges_a_line_that_was_not_said():
    lines = ["First line here.", "A line nobody read aloud xyzzy.", "Last line now."]
    heard = words("First line here Last line now")
    assert len(plan.align(lines, heard)) == 2


def test_by_time_cuts_into_scenes_that_cover_everything():
    heard = words("one two three. " * 10)
    spans = plan.by_time(heard)
    assert spans[0][0] == 0 and spans[-1][1] == len(heard) - 1
    assert all(b - a >= 0 for a, b in spans)


def test_chip_markup_makes_boxes_red_boxes_and_plain_words():
    out = build.chip_html("the [30 km] zone is still *closed*")
    assert out == ('<span class="pl">the</span><span class="ck">30 km</span><span class="pl">zone is still</span>'
                   '<span class="ck red">closed</span>')
    assert "&lt;b&gt;" in build.chip_html("[<b>]")                      # text is escaped


def test_landscape_tiles_reach_further_sideways_than_portrait():
    sc = {"kind": "satellite", "lat": 51.39, "lon": 30.1, "zoom": 14}
    p = tiles.tile_box(sc)
    q = tiles.tile_box({**sc, "_format": "landscape"})
    assert q[2] - q[0] > p[2] - p[0] and q[3] - q[1] < p[3] - p[1]


def test_block_stands_on_its_footprint():
    html = build.block_html(0, 0, {"lat": 0, "h_m": 100, "w_m": 20, "d_m": 10, "label": "100 m"}, 500, 400, mpp=1.0, zk=1.0)
    assert "left:490px;top:395px;width:20px;height:10px" in html and "translateZ(100px)" in html


def test_align_matches_a_spelled_number_with_digits():
    lines = ["It was 417 metres tall.", "Seventeen minutes later it was hit."]
    heard = words("It was 4 17 meters tall. 17 minutes later it was hit.")
    spans = plan.align(lines, heard)
    assert heard[spans[1][0]]["w"] == "17"
    assert plan.canon("Thirty-six".replace("-", "")) == "36" and plan.canon("four") == "4"


def test_mover_legs_keep_one_speed_and_point_the_way_they_fly():
    legs = build.mover_segments([(0, 0), (0, -300), (100, -300)], dur=4.0)
    assert [round(g["d"], 3) for g in legs] == [3.0, 1.0]           # 300 px then 100 px at one speed
    assert legs[1]["t"] == 3.0
    assert legs[0]["rot"] == 0.0 and legs[1]["rot"] == 90.0         # north, then east
