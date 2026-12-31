# -*- mode: python ; coding: utf-8 -*-
# PyInstaller folder build of the PC app (pc-app/openzoom_qt_app.py). Run by tools/make_pcapp_package.sh.
# A folder, not one file: Qt stays in separate, replaceable DLLs (LGPL-3.0) and the app starts faster.
import os
import re
from PyInstaller.utils.hooks import collect_submodules

APP = os.path.join(os.path.dirname(SPECPATH), 'pc-app')
UNUSED_QT = ('WebEngineCore WebEngineWidgets WebEngineQuick Pdf PdfWidgets PdfQuick Quick3D Charts DataVisualization Multimedia '
             'MultimediaWidgets Bluetooth Nfc Sensors SerialPort Sql Test Designer Help Location Positioning RemoteObjects Scxml '
             'SpatialAudio TextToSpeech VirtualKeyboard WebChannel WebSockets WebView Graphs ShaderTools NetworkAuth OpenGLWidgets '
             'Widgets UiTools SvgWidgets 3DCore 3DRender 3DInput 3DLogic 3DAnimation 3DExtras').split()

# What PyInstaller's Qt hooks bring along and the app never loads: about 70 MB of the folder. The window uses QtQuick with the Basic style,
# Templates, Dialogs, Effects and Shapes; tools/check_pcapp_folder.py fails the package when something that stayed needs something that went.
DROP = re.compile('|'.join((
    r'/lib(ssl|crypto)-3-x64\.dll$|/qopensslbackend\.dll$',   # a second OpenSSL, for a Qt plugin; the app's downloads use Python's own
    r'/opengl32sw\.dll$',                          # software OpenGL: Qt draws with Direct3D, which has its own software fallback
    r'^PySide6/translations/',                     # the app is in English
    r'/PIL/_avif\.',                               # no AVIF pictures are offered
    r'/Qt6(Labs(?!FolderListModel|QmlModels)|QuickControls2(Fusion|Imagine|Material|Universal|FluentWinUI3|Windows|Native)|QuickNativeStyle'
    r'|QuickParticles|QuickTimeline|QuickVectorImage|QuickTest|QuickShapesDesignHelpers|QmlLocalStorage|QmlXmlListModel|QmlDesignSupport|Sql|Test|Widgets)[^/]*\.dll$',
    r'^PySide6/qml/QtQuick/(Controls/(Fusion|Imagine|Material|Universal|FluentWinUI3|Windows|Native|designer)|NativeStyle|Particles|Timeline|VectorImage'
    r'|VirtualKeyboard|LocalStorage|Shapes/DesignHelpers|tooling)/',
    r'^PySide6/qml/(Qt/labs/(?!folderlistmodel|qmlmodels)|QtTest/|QtQml/(XmlListModel|DesignSupport)/)',
    r'\.qmltypes$',                                # for code editors
    r'^PySide6/plugins/(qmltooling|platforminputcontexts)/',
    r'/plugins/imageformats/q(tiff|pdf|tga|wbmp|icns)\.dll$',
    r'/plugins/platforms/qdirect2d\.dll$',
)))


def kept(toc):
    return [e for e in toc if not DROP.search('/' + e[0].replace('\\', '/')) and not DROP.search(e[0].replace('\\', '/'))]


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
a.binaries, a.datas = kept(a.binaries), kept(a.datas)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='OpenZoomTKLToolbox', console=False, upx=False,
          icon=os.path.join(APP, 'openzoom_app', 'assets', 'openzoom.ico'))
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name='OpenZoomTKLToolbox')
