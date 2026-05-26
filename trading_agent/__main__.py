import sys

# Force UTF-8 on stdio so log messages containing non-ASCII characters
# (Hindi text, em-dashes, ellipses) don't crash the Windows charmap codec.
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

from .cli import app

if __name__ == "__main__":
    app()
