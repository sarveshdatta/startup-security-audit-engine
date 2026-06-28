"""Shared, cross-cutting code for the Startup Security Audit Engine.

This package holds provider-neutral domain contracts that are consumed by the
backend, workers, and ai packages. It must remain free of third-party runtime
dependencies so it can be imported anywhere without additional installation.
"""
