"""The scheduled workers.

A worker is a **CLI command**, not a thread in the API process. A single
shop computer runs them from cron, and the API request path never carries
a scheduler (DEC-3).
"""
