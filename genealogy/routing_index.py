"""Conservative spatial lookup for the family router's collision checks."""

from collections import defaultdict
from math import floor


def segment_bounds(first, second, padding=0.0):
    return (min(first.x, second.x) - padding, min(first.y, second.y) - padding,
            max(first.x, second.x) + padding, max(first.y, second.y) + padding)


class _SpatialIndex:
    CELL_SIZE = 128.0
    MAX_ITEM_CELLS = 256

    def __init__(self):
        self._entries = []
        self._cells = defaultdict(list)
        self._large_entries = []

    def add(self, bounds, value):
        index = len(self._entries)
        self._entries.append((bounds, value))
        x1, y1, x2, y2 = self._cell_bounds(bounds)
        if (x2 - x1 + 1) * (y2 - y1 + 1) > self.MAX_ITEM_CELLS:
            self._large_entries.append(index)
            return
        for x in range(x1, x2 + 1):
            for y in range(y1, y2 + 1):
                self._cells[x, y].append(index)

    def _cell_bounds(self, bounds):
        return tuple(floor(value / self.CELL_SIZE) for value in bounds)

    def query(self, bounds):
        """Return every overlapping item in insertion order, including touches."""
        if not self._entries:
            return ()
        x1, y1, x2, y2 = self._cell_bounds(bounds)
        if (x2 - x1 + 1) * (y2 - y1 + 1) > len(self._entries):
            entries = self._entries
        else:
            indices = set(self._large_entries)
            for x in range(x1, x2 + 1):
                for y in range(y1, y2 + 1):
                    indices.update(self._cells.get((x, y), ()))
            entries = (self._entries[index] for index in sorted(indices))
        left, top, right, bottom = bounds
        return (value for (x1, y1, x2, y2), value in entries
                if x1 <= right and left <= x2 and y1 <= bottom and top <= y2)


class IndexedBoxes(dict):
    """A snapshot of the person boxes for one route-construction pass."""

    def __init__(self, boxes):
        super().__init__(boxes)
        self.index = _SpatialIndex()
        for xref, box in self.items():
            self.index.add((box.x, box.y, box.x + box.width, box.y + box.height), (xref, box))


class IndexedLines(list):
    """Route reservations in routing order, extended as each route is accepted."""

    def __init__(self, entries=()):
        super().__init__()
        self.index = _SpatialIndex()
        self.extend(entries)

    def append(self, value):
        super().append(value)
        _, first, second = value
        self.index.add(segment_bounds(first, second), value)

    def extend(self, entries):
        for value in entries:
            self.append(value)


def boxes_in_bounds(boxes, bounds):
    return boxes.index.query(bounds) if isinstance(boxes, IndexedBoxes) else boxes.items()


def lines_in_bounds(lines, bounds):
    return lines.index.query(bounds) if isinstance(lines, IndexedLines) else lines


def nearby_boxes(boxes, first, second, clearance):
    return boxes_in_bounds(boxes, segment_bounds(first, second, clearance))


def nearby_lines(lines, first, second, spacing):
    return lines_in_bounds(lines, segment_bounds(first, second, spacing))
