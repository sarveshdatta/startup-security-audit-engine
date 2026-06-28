"""Pytest + Hypothesis configuration for the shared testing-utilities suite.

Mirrors the per-package profile so generators are exercised with a minimum of
100 examples, consistent with the rest of the platform.
"""

from __future__ import annotations

from hypothesis import settings

settings.register_profile("sace", max_examples=100)
settings.load_profile("sace")
