from socials.db.posts import InstagramPostsStorage


def test_map_post_data_passes_through_real_engagement_and_cdn_link():
    storage = InstagramPostsStorage("audit_scratch_finance")
    mapped = storage._map_post_data({
        "post_url": "https://www.instagram.com/p/ABC123/",
        "author_name": "budget_with_bella",
        "caption": "3 apps that saved me $400/month",
        "num_of_followers": 12000,
        "num_of_likes": 850,
        "num_of_comments": 42,
        "num_of_reposts": 12,
        "cdn_link": "https://cdn.example.com/abc123.mp4",
    }, batch_id="test_batch")

    assert mapped["num_of_likes"] == 850
    assert mapped["num_of_comments"] == 42
    assert mapped["num_of_reposts"] == 12
    assert mapped["cdn_link"] == "https://cdn.example.com/abc123.mp4"
    assert mapped["author_handle"] == "budget_with_bella"


def test_map_post_data_defaults_to_sentinel_when_fields_missing():
    storage = InstagramPostsStorage("audit_scratch_finance")
    mapped = storage._map_post_data({
        "post_url": "https://www.instagram.com/p/XYZ789/",
        "author_name": "some_creator",
        "caption": "caption only, no engagement scraped",
    }, batch_id="test_batch")

    assert mapped["num_of_likes"] == -1
    assert mapped["num_of_comments"] == -1
    assert mapped["num_of_reposts"] == -1
    assert mapped["cdn_link"] == ""
