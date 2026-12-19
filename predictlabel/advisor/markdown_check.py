def has_unclosed_fence(text):
    """True when a ``` code block is opened and never closed (breaks the UI and PDF rendering)."""
    return sum(1 for line in text.splitlines() if line.strip().startswith("```")) % 2 == 1
