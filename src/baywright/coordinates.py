"""Aisle-bay-level coordinates, written one way.

A coordinate is printed on pick lists, location labels and reports, so the
padding has to be decided once: two digits each, which sorts as text and still
fits a shelf label.
"""

from __future__ import annotations


def format_coordinate(*, aisle: int, bay: int, level: int) -> str:
    """Render one location coordinate, padded so it sorts and prints the same."""
    return f"{aisle:02d}-{bay:02d}-{level:02d}"


class Located:
    """Anything with an aisle, a bay and a level renders its coordinate the same way.

    The specification and the stored record both describe a place; the coordinate
    string is one rule, so it is written once and inherited rather than copied.
    """

    aisle: int
    bay: int
    level: int

    @property
    def coordinate(self) -> str:
        """The aisle-bay-level coordinate used for ordering and reporting."""
        return format_coordinate(aisle=self.aisle, bay=self.bay, level=self.level)
