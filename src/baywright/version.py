"""Single source of truth for the released version.

The number here is the version that was last tagged. A release bumps this file,
`pyproject.toml` and the changelog together, and a test fails when the three
disagree, because a tool that prints a version nobody can check out is worse than
one that prints none.
"""

from typing import Final

__version__: Final = "0.104.0"
