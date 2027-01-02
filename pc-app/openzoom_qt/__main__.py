import os
import sys

if __package__:
    from .main import main
else:                                   # run as a file: what "Start with Windows" does when the app runs from source
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from openzoom_qt.main import main

sys.exit(main())
