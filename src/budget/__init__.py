"""Personal finance / budget analysis package.

Layers:
    io/             load raw exports, write/read the editable review layer
    categorization/ best-effort spend categorization
    analysis/       cleaning, aggregations, and the raw -> edited -> cleaned pipeline
    viz/            matplotlib figure builders (presentation-agnostic)

The Streamlit app (``src/app.py``) is the only presentation layer and depends on
these; business logic never imports Streamlit.
"""
