"""Entry point for a packaged build of the GPU-drawn interface (PyInstaller)."""
import sys

from openzoom_qt.main import main

if __name__ == "__main__":
    sys.exit(main())
