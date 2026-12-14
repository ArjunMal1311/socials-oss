from socials.pipeline.prompts.script_request import build_user_message
from socials.pipeline.script import script_generator as sg
from socials.pipeline.script import style_reference

FILE = "# Reference\n\nintro\n" + "".join(
    f"\n## {i}. KV{i} · 2026-10-0{i} · {1000 * i:,} plays\n- Link: https://www.instagram.com/reel/KV{i}/\n[0:00] hook line {i}\n"
    for i in range(1, 9))


def _root(monkeypatch, tmp_path, text=FILE):
    folder = tmp_path / "reports" / "reels" / "my-niche"
    folder.mkdir(parents=True)
    if text is not None:
        (folder / "reference-scripts-someone.md").write_text(text)
    monkeypatch.setattr(style_reference, "get_project_root", lambda: str(tmp_path))


def test_no_reference_file_means_an_empty_block_and_no_codes(monkeypatch, tmp_path):
    _root(monkeypatch, tmp_path, text=None)
    assert style_reference.reference_block("my-niche") == "" and style_reference.reference_codes("my-niche") == frozenset()


def test_the_block_holds_only_the_top_reels_and_drops_the_file_intro(monkeypatch, tmp_path):
    _root(monkeypatch, tmp_path)
    block = style_reference.reference_block("my-niche")
    assert "hook line 1" in block and "hook line 6" in block and "hook line 7" not in block and "intro" not in block


def _fake_posts(monkeypatch):
    row = {"post_url": "https://www.instagram.com/p/OWN1/", "scraped_at": "2026-11-01",
           "video_context": {"engagement_rate_pct": 5, "content_summary": "I built a parser", "core_claim": "it reads 2,000 rows",
                             "hook_opening_line": "So I found this thing", "full_transcript": "so I found this thing called x"}}

    class Posts:
        def __init__(self, slug): pass
        def get_posts_with_context(self, verbose=False): return [row]

    monkeypatch.setattr(sg, "InstagramCreatorPostsStorage", Posts)


def test_own_videos_keep_their_hook_and_transcript_without_a_reference(monkeypatch, tmp_path):
    _root(monkeypatch, tmp_path, text=None)
    _fake_posts(monkeypatch)
    block = sg._build_own_videos_block("my-niche", False)
    assert "Hook: So I found this thing" in block and "Transcript:" in block


def test_with_a_reference_own_videos_are_facts_only(monkeypatch, tmp_path):
    _root(monkeypatch, tmp_path)
    _fake_posts(monkeypatch)
    block = sg._build_own_videos_block("my-niche", False)
    assert "I built a parser" in block and "it reads 2,000 rows" in block
    assert "So I found this thing" not in block and "Transcript" not in block and "Hook:" not in block


def _message(style):
    return build_user_message({"core_topic": "t"}, {}, "ctx", "kb", "niche", "src", "OWNBLOCK", "RECENT", style)


def test_the_prompt_has_a_style_section_and_says_own_videos_are_not_a_style_source_only_with_a_reference():
    with_ref, without = _message("REFBLOCK"), _message("")
    assert "STYLE REFERENCE" in with_ref and "REFBLOCK" in with_ref and "NOT a style source" in with_ref
    assert "STYLE REFERENCE" not in without and "and how they talk" in without
    assert with_ref.index("OWNBLOCK") < with_ref.index("REFBLOCK") < with_ref.index("RECENT")
