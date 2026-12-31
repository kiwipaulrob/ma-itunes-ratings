from ma_itunes_ratings.ratings import itunes_rating_to_stars


def test_grid_values_map_to_whole_stars():
    assert itunes_rating_to_stars(20) == 1.0
    assert itunes_rating_to_stars(40) == 2.0
    assert itunes_rating_to_stars(60) == 3.0
    assert itunes_rating_to_stars(80) == 4.0
    assert itunes_rating_to_stars(100) == 5.0


def test_unrated_values_map_to_none():
    assert itunes_rating_to_stars(None) is None
    assert itunes_rating_to_stars(0) is None
    assert itunes_rating_to_stars(-5) is None


def test_off_grid_values_round_to_half_stars():
    assert itunes_rating_to_stars(1) == 0.5
    assert itunes_rating_to_stars(10) == 0.5
    assert itunes_rating_to_stars(30) == 1.5
    assert itunes_rating_to_stars(50) == 2.5
    assert itunes_rating_to_stars(70) == 3.5
    assert itunes_rating_to_stars(90) == 4.5


def test_values_above_the_scale_are_clamped():
    assert itunes_rating_to_stars(120) == 5.0
