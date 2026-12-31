from ma_itunes_ratings.paths import library_key, normalize_path, strip_drive

KEY = "music/artist/album/01 track.mp3"


def test_windows_itunes_location():
    assert library_key("P:\\music\\Artist\\Album\\01 Track.mp3") == KEY


def test_url_encoded_xml_location():
    url = "file://localhost/P:/music/Artist/Album/01%20Track.mp3"
    assert library_key(url) == KEY


def test_provider_path_with_share_prefix():
    assert library_key("pdrive/music/Artist/Album/01 Track.mp3") == KEY


def test_provider_path_without_prefix():
    assert library_key("music/Artist/Album/01 Track.mp3") == KEY


def test_path_outside_the_root_is_not_a_key():
    assert library_key("/mnt/other/Artist/01 Track.mp3") is None


def test_forward_slashes_and_case():
    assert normalize_path("P:\\music\\\\Artist\\").lower() == "p:/music/artist/"
    assert strip_drive("p:/music/x.mp3") == "music/x.mp3"
    assert strip_drive("/music/x.mp3") == "music/x.mp3"
