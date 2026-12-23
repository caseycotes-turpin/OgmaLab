# PyInstaller spec – Windows build of OgmaLab (one folder: dist/OgmaLab/OgmaLab.exe).
# Build:  pyinstaller --noconfirm OgmaLab.spec
# Whisper / PyTorch are left out (several GB): transcription is available when running from source.
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = [("translations", "translations"), ("tutorials", "tutorials"), ("browser_connector", "browser_connector"), ("models", "models")]
for pkg in ("mne", "factor_analyzer", "statsmodels", "flask", "imageio_ffmpeg", "pywt", "fr_core_news_md", "en_core_web_md"):
    datas += collect_data_files(pkg)

hiddenimports = (collect_submodules("mne") + collect_submodules("statsmodels") + collect_submodules("patsy")
                 + collect_submodules("neurokit2") + collect_submodules("pywt")
                 + ["sklearn.cluster", "sklearn.metrics", "factor_analyzer.rotator", "factor_analyzer.factor_analyzer",
                    "pyreadstat", "openpyxl", "flask_cors", "docx", "fitz", "pymupdf", "cv2", "imageio_ffmpeg",
                    "video_track", "video_sync", "multicam_window", "transcript", "web_capture",
                    "connector_window", "mcp_tools", "mcp_window", "physio_core", "physio_window", "multimodal_core",
                    "multimodal_window", "agreement", "agreement_window", "anonymize", "anonymize_window", "face_blur",
                    "face_window", "reports", "report_window", "fr_core_news_md", "en_core_web_md", "spacy.lang.fr",
                    "spacy.lang.en", "cryptography.fernet"])

excludes = ["torch", "torchvision", "torchaudio", "whisper", "triton", "tensorflow", "IPython", "jupyter",
            "notebook", "PyQt5", "PyQt6", "tkinter", "pytest", "numba", "llvmlite", "tiktoken"]

a = Analysis(["main.py"], pathex=[], datas=datas, hiddenimports=hiddenimports, excludes=excludes, noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="OgmaLab", console=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="OgmaLab", upx=False)

# Passerelle MCP (assistants IA externes) : petit exécutable console, bibliothèque standard uniquement.
mcp_a = Analysis(["ogmalab_mcp.py"], pathex=[], excludes=excludes + ["PySide6", "numpy", "pandas", "scipy", "cv2",
                 "matplotlib", "mne", "statsmodels", "sklearn", "neurokit2", "pywt", "fitz", "pymupdf", "requests", "flask"])
mcp_pyz = PYZ(mcp_a.pure)
mcp_exe = EXE(mcp_pyz, mcp_a.scripts, mcp_a.binaries, mcp_a.datas, name="ogmalab-mcp", console=True, upx=False)

# ---------------------------------------------------------------- licence files shipped with the build
import os
import shutil
import sys
from importlib import metadata

DIST_DIR = os.path.join(DISTPATH, "OgmaLab")
BUNDLED = ["opencv-contrib-python", "imageio-ffmpeg", "PySide6", "shiboken6", "PyMuPDF", "numpy", "pandas", "scipy", "statsmodels", "patsy", "matplotlib",
           "scikit-learn", "factor_analyzer", "mne", "neurokit2", "PyWavelets", "pyreadstat", "openpyxl", "python-docx", "requests", "flask",
           "flask-cors", "werkzeug", "spacy", "fr_core_news_md", "en_core_web_md", "thinc", "blis", "cymem", "preshed",
           "murmurhash", "srsly", "catalogue", "confection", "wasabi", "weasel", "spacy-legacy", "spacy-loggers",
           "smart_open", "cloudpathlib", "cryptography", "cffi"]
shutil.copyfile("LICENSE", os.path.join(DIST_DIR, "LICENSE.txt"))
shutil.copyfile(os.path.join(DISTPATH, "ogmalab-mcp.exe"), os.path.join(DIST_DIR, "ogmalab-mcp.exe"))
shutil.copyfile("AI-ASSISTANT-ACCESS.md", os.path.join(DIST_DIR, "AI-ASSISTANT-ACCESS.md"))
lic_dir = os.path.join(DIST_DIR, "licenses")
os.makedirs(lic_dir, exist_ok=True)
lines = ["OgmaLab – third-party notices",
         "",
         "OgmaLab itself is released under the MIT License (LICENSE.txt). Source code:",
         "https://github.com/caseycotes-turpin/OgmaLab",
         "",
         "This Windows build bundles the Python runtime and the libraries below. Each keeps its own license; the",
         "license files are in the 'licenses' folder. PyMuPDF is licensed under the GNU AGPL v3.0 and PySide6 (Qt)",
         "under the GNU LGPL v3.0; their source code is available from https://github.com/pymupdf/PyMuPDF and",
         "https://code.qt.io/. factor_analyzer (factor analysis) is licensed under the GNU GPL v2.0 or later; source:",
         "https://github.com/EducationalTestingService/factor_analyzer. The French language model fr_core_news_md is",
         "licensed under the LGPL-LR; source: https://github.com/explosion/spacy-models. The face detection model",
         "YuNet (Shiqi Yu, OpenCV Zoo) is under the MIT License (licenses/YuNet). The complete source code of OgmaLab is available at the address above.",
         "",
         f"- Python {sys.version.split()[0]}: Python Software Foundation License"]
py_lic = os.path.join(sys.base_prefix, "LICENSE.txt")
if os.path.exists(py_lic):
    os.makedirs(os.path.join(lic_dir, "Python"), exist_ok=True)
    shutil.copyfile(py_lic, os.path.join(lic_dir, "Python", "LICENSE.txt"))
for name in BUNDLED:
    dist = metadata.distribution(name)
    md = dist.metadata
    lic = md.get("License-Expression") or (md.get("License") or "").strip().splitlines()[0:1]
    lic = lic if isinstance(lic, str) else (lic[0] if lic else "")
    if not lic or len(lic) > 80 or lic.lower().startswith(("copyright", "license agreement")):
        classifiers = [c.split("::")[-1].strip() for c in (md.get_all("Classifier") or []) if c.startswith("License")]
        lic = ", ".join(classifiers) or "see the license file"
    lic = {"factor_analyzer": "GPL-2.0-or-later"}.get(md["Name"], lic)  # no licence field in its metadata
    lines.append(f"- {md['Name']} {dist.version}: {lic}")
    target = os.path.join(lic_dir, md["Name"])
    for f in dist.files or []:
        base = os.path.basename(str(f)).upper()
        if ".dist-info" in str(f) and any(k in base for k in ("LICENSE", "COPYING", "NOTICE", "AFFERO")):
            os.makedirs(target, exist_ok=True)
            shutil.copyfile(f.locate(), os.path.join(target, os.path.basename(str(f))))
    if md["Name"] in ("PySide6", "shiboken6"):
        # The Qt wheels ship only the commercial licence text: add the LGPL v3 (and the GPL v3 it builds on).
        os.makedirs(target, exist_ok=True)
        for txt in ("LGPL-3.0.txt", "GPL-3.0.txt"):
            shutil.copyfile(os.path.join("installer", "licenses", txt), os.path.join(target, txt))
# imageio-ffmpeg ships a GPL v3 build of the ffmpeg program; OgmaLab only runs it as a separate process.
import imageio_ffmpeg
_ff = imageio_ffmpeg.get_ffmpeg_exe()
lines += ["",
          f"- ffmpeg program ({os.path.basename(_ff)}, shipped by imageio-ffmpeg): GNU GPL v3.0. OgmaLab runs it as a",
          "  separate program to read and write videos. Source code: https://ffmpeg.org/download.html and",
          "  https://www.gyan.dev/ffmpeg/builds/ (build used by imageio-ffmpeg)."]
os.makedirs(os.path.join(lic_dir, "ffmpeg"), exist_ok=True)
os.makedirs(os.path.join(lic_dir, "YuNet"), exist_ok=True)
shutil.copyfile(os.path.join("models", "LICENSE-YuNet.txt"), os.path.join(lic_dir, "YuNet", "LICENSE.txt"))
shutil.copyfile(os.path.join("installer", "licenses", "GPL-3.0.txt"), os.path.join(lic_dir, "ffmpeg", "GPL-3.0.txt"))
with open(os.path.join(DIST_DIR, "THIRD-PARTY-NOTICES.txt"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines) + "\n")
