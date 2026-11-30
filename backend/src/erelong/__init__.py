"""erelong: a self-hosted, ADHD-friendly kanban planner for households."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("erelong")
except PackageNotFoundError:  # running from a source tree that was never installed
    __version__ = "0.0.0"
