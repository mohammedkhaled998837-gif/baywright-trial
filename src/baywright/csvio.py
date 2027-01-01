"""CSV text in and out, with the header treated as part of the contract.

A CSV file is an agreement with another system, so the columns are fixed and
named rather than guessed. Export writes the header it means to write; import
refuses a file whose header is not exactly the expected set, because a column
renamed upstream silently moves a value into the wrong field and the import
still succeeds.

The dialect is the plainest one: comma separated, one header row, values quoted
only when they have to be, and a line ending of ``\\n`` so a file produced on one
machine reads the same on another.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Sequence

from baywright.errors import InputError

LINE_END = "\n"


def write_csv(columns: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    """Render a header and its rows as one CSV document."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator=LINE_END)
    writer.writerow(list(columns))
    writer.writerows([list(row) for row in rows])
    return buffer.getvalue()


def read_csv(text: str, columns: Sequence[str], *, source: str) -> list[tuple[int, dict[str, str]]]:
    """Parse a CSV document into numbered rows, refusing a header that does not match.

    The line number is the row's position in the file counting the header, so an
    error report names the line an editor shows.
    """
    reader = csv.reader(io.StringIO(text.removeprefix("\ufeff")))
    try:
        header = next(reader)
    except StopIteration as exc:
        raise InputError("the file is empty", source=source) from exc
    cleaned = [column.strip() for column in header]
    if cleaned != list(columns):
        missing = [col for col in columns if col not in cleaned]
        detail = f"missing {', '.join(missing)}" if missing else f"expected {', '.join(columns)}"
        raise InputError(
            f"the header does not match this kind of record, {detail}",
            source=source,
            expected=list(columns),
            found=cleaned,
        )
    rows: list[tuple[int, dict[str, str]]] = []
    for offset, values in enumerate(reader, start=2):
        if not values or all(not value.strip() for value in values):
            continue
        if len(values) != len(columns):
            raise InputError(
                "a row has the wrong number of values",
                source=source,
                line=offset,
                expected=len(columns),
                found=len(values),
            )
        rows.append((offset, dict(zip(columns, (value.strip() for value in values), strict=True))))
    return rows
