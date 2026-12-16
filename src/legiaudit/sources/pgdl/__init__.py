"""PGDL is a compare-only source. This package must not fetch or persist its text."""

from legiaudit.sources.guard import CompareOnlyError, assert_may_store

__all__ = ["CompareOnlyError", "assert_may_store"]
