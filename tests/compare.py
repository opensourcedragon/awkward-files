"""Put pictures in the shape that `content` uses, and compare what a reader found with it."""

from typing import Any


def corners(pixels: Any) -> dict[str, Any]:
    """Describe an array of rows of red, green, blue and opacity."""
    height, width = pixels.shape[:2]
    places = {
        "top left": (0, 0),
        "top right": (0, -1),
        "bottom right": (-1, -1),
        "bottom left": (-1, 0),
    }
    colours = {name: pixels[place].tolist() for name, place in places.items()}
    return {"width": width, "height": height, "corners": colours}


def same(found: Any, content: Any) -> bool:
    """Whether they are equal, allowing colours to be out by 3."""
    if not (isinstance(content, dict) and "corners" in content):
        return bool(found == content)
    return (
        (found["width"], found["height"]) == (content["width"], content["height"])
        and found["corners"].keys() == content["corners"].keys()
        and all(
            abs(a - b) <= 3
            for name, colour in content["corners"].items()
            for a, b in zip(found["corners"][name], colour, strict=True)
        )
    )
