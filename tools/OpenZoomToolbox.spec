# -*- mode: python ; coding: utf-8 -*-
# PyInstaller folder build of the PC app (pc-app/openzoom_qt_app.py). Run by tools/make_pcapp_package.sh.
# A folder, not one file: Qt stays in separate, replaceable DLLs (LGPL-3.0) and the app starts faster.
import os
from PyInstaller.utils.hooks import collect_submodules

APP = os.path.join(os.path.dirname(SPECPATH), 'pc-app')
UNUSED_QT = ('WebEngineCore WebEngineWidgets WebEngineQuick Pdf PdfWidgets PdfQuick Quick3D Charts DataVisualization Multimedia '
             'MultimediaWidgets Bluetooth Nfc Sensors SerialPort Sql Test Designer Help Location Positioning RemoteObjects Scxml '
             'SpatialAudio TextToSpeech VirtualKeyboard WebChannel WebSockets WebView Graphs ShaderTools NetworkAuth OpenGLWidgets '
             'Widgets UiTools SvgWidgets 3DCore 3DRender 3DInput 3DLogic 3DAnimation 3DExtras').split()

a = Analysis(
    [os.path.join(APP, 'openzoom_qt_app.py')],
    pathex=[APP],
    datas=[(os.path.join(APP, 'openzoom_qt', 'qml'), 'openzoom_qt/qml'),
           (os.path.join(APP, 'openzoom_app', 'assets'), 'openzoom_app/assets'),
           (os.path.join(APP, 'sensors_helper', 'bin'), 'sensors_helper')],
    hiddenimports=['psutil', 'darkdetect', 'PIL.ImageDraw'] + collect_submodules('bleak') + collect_submodules('winrt')
    + collect_submodules('openzoom_app'),
    excludes=['tkinter'] + ['PySide6.' + m for m in UNUSED_QT],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='OpenZoomTKLToolbox', console=False, upx=False,
          icon=os.path.join(APP, 'openzoom_app', 'assets', 'openzoom.ico'))
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name='OpenZoomTKLToolbox')
