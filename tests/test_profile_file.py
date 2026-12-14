import pytest

from socials.pipeline.context import profile_file as pf


def write(tmp_path, text):
    p = tmp_path / "p.yaml"
    p.write_text(text)
    return str(p)


GOOD = """
slug: My-Niche
creator_context:
  offer: {what_they_make: recipes}
settings: {reels_per_day: 2}
targets: ["@Cook_One", cook_one, cook_two]
"""


def test_example_profile_loads():
    prof = pf.load_profile_file("profiles/example.yaml")
    assert prof["slug"] == "example" and prof["targets"]


def test_handles_are_normalised_and_deduplicated(tmp_path):
    prof = pf.load_profile_file(write(tmp_path, GOOD))
    assert prof["slug"] == "my-niche"
    assert prof["targets"] == ["cook_one", "cook_two"]


@pytest.mark.parametrize("text,msg", [
    ("slug: 'bad slug'", "slug"),
    ("slug: ok\ncreator_context: {}\ntargets: [a]", "what_they_make"),
    ("slug: ok\ncreator_context: {offer: {what_they_make: x}}\ntargets: [a]\nsettings: {reels: 3}", "unknown settings"),
    ("- not\n- a mapping", "mapping"),
])
def test_bad_files_say_what_is_wrong(tmp_path, text, msg):
    with pytest.raises(pf.ProfileFileError, match=msg):
        pf.load_profile_file(write(tmp_path, text))
