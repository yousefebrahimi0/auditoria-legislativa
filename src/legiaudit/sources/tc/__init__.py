"""Tribunal Constitucional pages are compare-only.

Rulings with força obrigatória geral are read from the Diário da República,
where they are published, and not from tribunalconstitucional.pt.
"""

from legiaudit.sources.guard import CompareOnlyError, assert_may_store

__all__ = ["CompareOnlyError", "assert_may_store"]
