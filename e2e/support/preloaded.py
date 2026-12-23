"""Importing Artwall ahead of the servers of the tests.

Only the process that servers are forked from imports this. Importing Artwall takes
seconds, mostly for the Curator's libraries, and starting a server from there takes a
fraction of one.
"""

from __future__ import annotations

import os
import sys
from tempfile import TemporaryDirectory

# Importing the app also creates one, which must not find a developer's own data.
with TemporaryDirectory() as empty:
    os.environ.update(ART_ROOT=empty, DATA_DIR=empty)
    import artwall.app  # noqa: F401
    from artwall.scanning import changes

# Tests do not copy slowly, so automatic scans may follow soon.
changes.QUIET_SECONDS = 0.25

# A server imports this module again, and so creates its app with its own settings and
# only after it prepared its data, as it does when it is started by itself.
del sys.modules["artwall.app"]
