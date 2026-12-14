from socials.db.learning import InstagramLearningStorage


def test_map_learning_data_passes_through_media_available_true():
    storage = InstagramLearningStorage("audit_scratch_finance")
    mapped = storage._map_learning_data({
        "post_url": "https://www.instagram.com/p/ABC123/",
        "media_available": True,
    }, batch_id="test_batch")
    assert mapped["media_available"] is True


def test_map_learning_data_defaults_media_available_false():
    storage = InstagramLearningStorage("audit_scratch_finance")
    mapped = storage._map_learning_data({
        "post_url": "https://www.instagram.com/p/XYZ789/",
    }, batch_id="test_batch")
    assert mapped["media_available"] is False
