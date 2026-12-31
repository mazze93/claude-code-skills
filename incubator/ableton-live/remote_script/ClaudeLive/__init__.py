"""ClaudeLive: lets Claude Code drive Ableton Live over a loopback, token-gated bridge."""


def create_instance(c_instance):
    # Imported here so core.py stays importable (and testable) outside Live.
    from .claude_live import ClaudeLive
    return ClaudeLive(c_instance)
