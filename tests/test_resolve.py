from links.model import Link
from links.resolve import Ambiguous, Found, NotFound, exact, resolve

WELL = Link("https://wellspringmeds.com/", "vorpal22", ("wellspring",))
LOPE = Link("https://wellspringmeds.com/products/x", "vorpal22", ("digestion", "loperamide", "stomach"))
WANI = Link("https://www.wanikani.com/", "vorpal22", ("wanikani",))
WALL = Link("https://wall.example/", None, ("wallpaper",))
LINKS = (WELL, LOPE, WANI, WALL)


def test_exact_beats_prefix():
    assert resolve(LINKS, ["wellspring"]) == Found(WELL)


def test_unique_prefix():
    assert resolve(LINKS, ["lop"]) == Found(LOPE)
    assert resolve(LINKS, ["WANI"]) == Found(WANI)


def test_substring_fallback():
    assert resolve(LINKS, ["mach"]) == Found(LOPE)


def test_ambiguous_prefix():
    assert resolve(LINKS, ["w"]) == Ambiguous((WELL, WANI, WALL))


def test_terms_intersect():
    assert resolve(LINKS, ["wa", "kani"]) == Found(WANI)


def test_not_found_suggests():
    match resolve(LINKS, ["wellsprng"]):
        case NotFound(suggestions):
            assert "wellspring" in suggestions
        case other:
            raise AssertionError(other)


def test_empty_query():
    assert resolve(LINKS, []) == NotFound(())


def test_exact_lookup():
    assert exact(LINKS, "Stomach") == LOPE
    assert exact(LINKS, "stom") is None
