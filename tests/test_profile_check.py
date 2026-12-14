"""`profile check` names what a profile is missing before ideas can be specific."""
from socials.pipeline.context.profile_file import content_gaps, load_profile_file

FULL = {
    "identity": {"niche": "budget solo travel in India"},
    "offer": {"what_they_make": "diary reels of one day on a trip, own footage, voiceover"},
    "audience": {"who": "young Indians planning cheap trips", "pains": ["trips cost too much"]},
    "voice": {"tone": "warm", "language": "English"},
    "format_prefs": {"face_on_camera": False},
    "content_strategy": {"core_topics": ["one day in a place", "food", "costs"]},
}


def test_a_complete_profile_is_ready():
    assert content_gaps(FULL) == []


def test_missing_vague_and_example_text_are_named():
    cc = {**FULL, "identity": {"niche": "travel"}, "voice": {"tone": "warm"},
          "offer": {"what_they_make": "short screen-recorded reels that run one coding tool or trick on a real repo"},
          "content_strategy": {"core_topics": ["food"]}}
    gaps = "\n".join(content_gaps(cc))
    assert "identity.niche: too vague" in gaps
    assert "voice.language: missing" in gaps
    assert "offer.what_they_make: still the example text" in gaps
    assert "core_topics: only 1" in gaps


def test_face_on_camera_false_counts_as_answered():
    assert not any("face_on_camera" in g for g in content_gaps(FULL))


def test_the_example_file_is_flagged_as_example():
    assert content_gaps(load_profile_file("profiles/example.yaml")["creator_context"])
