import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from openzoom_app.bootstrap import ensure

if ensure():
    from openzoom_app.gui import main
    main()
