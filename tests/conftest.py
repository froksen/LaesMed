"""Fælles for alle tests."""

import os

# Testene sammenligner med de danske tekster, også på en computer på engelsk (CI)
os.environ["LAESMED_UI_SPROG"] = "da"
