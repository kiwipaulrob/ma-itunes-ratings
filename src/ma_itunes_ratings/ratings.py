"""Conversion between iTunes rating values and Music Assistant stars."""

#: iTunes stores a song rating as 0-100, 20 points per star (0 means unrated).
POINTS_PER_STAR = 20

#: Music Assistant keeps star ratings in half-star steps, 0.5 to 5.0.
MIN_STARS = 0.5
MAX_STARS = 5.0


def itunes_rating_to_stars(rating: int | float | None) -> float | None:
    """Convert an iTunes rating (0-100) to Music Assistant stars (0.5-5.0).

    A missing, zero or negative rating means "not rated" and converts to None.
    A value that does not sit on the 20-point grid is rounded to the nearest
    half star, and values outside the range are clamped.
    """
    if rating is None or rating <= 0:
        return None
    stars = rating / POINTS_PER_STAR
    stars = round(stars * 2) / 2
    return max(MIN_STARS, min(MAX_STARS, stars))
