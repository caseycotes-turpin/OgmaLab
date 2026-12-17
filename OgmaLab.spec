# PyInstaller spec – Windows build of OgmaLab (one folder: dist/OgmaLab/OgmaLab.exe).
# Build:  pyinstaller --noconfirm OgmaLab.spec
# Whisper / PyTorch are left out (several GB): transcription is available when running from source.
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = [("translations", "translations"), ("tutorials", "tutorials")]
for pkg in ("mne", "factor_analyzer", "statsmodels", "flask"):
    datas += collect_data_files(pkg)

hiddenimports = (collect_submodules("mne") + collect_submodules("statsmodels") + collect_submodules("patsy")
                 + ["sklearn.cluster", "sklearn.metrics", "factor_analyzer.rotator", "factor_analyzer.factor_analyzer",
                    "pyreadstat", "openpyxl", "flask_cors", "docx", "fitz", "pymupdf"])

excludes = ["torch", "torchvision", "torchaudio", "whisper", "triton", "tensorflow", "IPython", "jupyter",
            "notebook", "PyQt5", "PyQt6", "tkinter", "pytest", "numba", "llvmlite", "tiktoken", "cv2"]

a = Analysis(["main.py"], pathex=[], datas=datas, hiddenimports=hiddenimports, excludes=excludes, noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="OgmaLab", console=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="OgmaLab", upx=False)
