"""Import every model here so that it is registered on Base.metadata."""

from todoops.models.todo import Todo

__all__ = ["Todo"]
