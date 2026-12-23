"""OgmaLab – floutage des visages d'une vidéo, hors ligne (YuNet + ffmpeg, module sans Qt).

ffmpeg décode la vidéo à cadence constante, dans le bon sens : l'image n est toujours à n / fps secondes, même
pour une vidéo de téléphone à cadence variable, et le son reste synchronisé. Les visages repérés d'une image à
l'autre sont reliés en zones ; les trous courts sont comblés. Coordonnées normalisées (0..1) : (x, y, l, h).
"""
import contextlib
import os
import re
import subprocess
import sys
import tempfile

import numpy as np

from i18n import tr, trf
from video_sync import ffmpeg_exe

MODEL = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "models",
                     "face_detection_yunet_2026may.onnx")
WORK_SIZE = 960            # plus grand côté des images analysées (et de la vidéo de travail)
MIN_SCORE = 0.6            # bas exprès : mieux vaut une zone en trop, que l'on décoche, qu'un visage oublié
GAP_S, PAD_S = 1.0, 0.4    # trou comblé ; prolongement avant et après chaque apparition
MARGIN = 0.3               # marge autour du visage (cheveux, oreilles, mouvement)
FLAGS = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


class Cancelled(Exception):
    pass


def _cv2():
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError(tr("Le floutage des visages demande OpenCV (pip install opencv-contrib-python).")) from exc
    return cv2


def probe(path):
    """{fps, width, height, frames, audio} après rotation automatique de l'image."""
    cv2 = _cv2()
    info = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", path], capture_output=True,
                          creationflags=FLAGS).stderr.decode("utf-8", "replace")
    first = subprocess.run([ffmpeg_exe(), "-v", "error", "-i", path, "-map", "0:v:0", "-frames:v", "1", "-f",
                            "image2pipe", "-c:v", "png", "-"], capture_output=True, creationflags=FLAGS).stdout
    image = cv2.imdecode(np.frombuffer(first, np.uint8), cv2.IMREAD_COLOR) if first else None
    if image is None:
        raise RuntimeError(trf("Impossible d'ouvrir la vidéo : {0}", path))
    m = re.search(r"Video:.*?([\d.]+)(k?) fps", info) or re.search(r"Video:.*?([\d.]+)(k?) tbr", info)
    fps = min(max(float(m.group(1)) * (1000 if m.group(2) else 1), 1.0), 60.0) if m else 25.0
    d = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info)
    seconds = int(d.group(1)) * 3600 + int(d.group(2)) * 60 + float(d.group(3)) if d else 0
    return {"fps": fps, "width": image.shape[1], "height": image.shape[0], "frames": max(int(round(seconds * fps)), 1),
            "audio": bool(re.search(r"Stream #.*Audio:", info))}


def work_size(info):
    scale = min(WORK_SIZE / max(info["width"], info["height"]), 1.0)
    return max(int(info["width"] * scale) // 2 * 2, 2), max(int(info["height"] * scale) // 2 * 2, 2)


def read_frames(path, fps, width, height):
    """Images BGR successives, à cadence constante et à la taille demandée."""
    with tempfile.TemporaryFile() as err:
        proc = subprocess.Popen([ffmpeg_exe(), "-v", "error", "-i", path, "-map", "0:v:0", "-r", f"{fps:g}", "-vf",
                                 f"scale={width}:{height}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
                                stdout=subprocess.PIPE, stderr=err, creationflags=FLAGS)
        size = width * height * 3
        try:
            while True:
                data = proc.stdout.read(size)
                if len(data) < size:
                    break
                yield np.frombuffer(data, np.uint8).reshape(height, width, 3)
        finally:
            proc.stdout.close()
            if proc.poll() is None:
                proc.kill()
            proc.wait()


class _Writer:
    """Encodage H.264 par ffmpeg ; écrit dans un fichier provisoire, renommé quand tout a réussi."""

    def __init__(self, path, fps, width, height, options, audio_from=None):
        self.path, self.partial = path, path + ".partiel.mp4"
        self._err = tempfile.TemporaryFile()
        cmd = [ffmpeg_exe(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}",
               "-r", f"{fps:g}", "-i", "-"]
        if audio_from:
            cmd += ["-i", audio_from, "-map", "0:v", "-map", "1:a:0", "-c:a", "aac", "-b:a", "192k"]
        else:
            cmd += ["-an"]
        cmd += ["-map_metadata", "-1", "-map_chapters", "-1", "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-c:v", "libx264",
                "-pix_fmt", "yuv420p", *options, "-movflags", "+faststart", self.partial]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=self._err, creationflags=FLAGS)

    def write(self, frame):
        try:
            self.proc.stdin.write(frame.tobytes())
        except OSError as exc:
            raise RuntimeError(self._message()) from exc

    def _message(self):
        self.proc.wait()
        self._err.seek(0)
        lines = self._err.read().decode("utf-8", "replace").strip().splitlines()
        return trf("La vidéo n'a pas pu être enregistrée : {0}", lines[-1] if lines else self.proc.returncode)

    def finish(self):
        try:
            self.proc.stdin.close()
        except OSError:
            raise RuntimeError(self._message()) from None
        if self.proc.wait() != 0:
            raise RuntimeError(self._message())
        self._err.close()
        os.replace(self.partial, self.path)

    def abort(self):
        if self.proc.poll() is None:
            self.proc.kill()
        self.proc.wait()
        with contextlib.suppress(OSError):       # tuyau déjà rompu par l'arrêt de ffmpeg
            self.proc.stdin.close()
        self._err.close()
        if os.path.exists(self.partial):
            os.remove(self.partial)


# ---------------------------------------------------------------------- repérage
def make_detector(width, height):
    cv2 = _cv2()
    with open(MODEL, "rb") as fh:                 # lu par Python : le chemin peut contenir des accents
        model = np.frombuffer(fh.read(), np.uint8)
    return cv2.FaceDetectorYN.create("onnx", model, np.empty(0, np.uint8), (width, height), MIN_SCORE, 0.3, 500)


def detect(path, proxy_path, progress=None, cancelled=None):
    """Repère les visages de chaque image et écrit une vidéo de travail réduite (pour la relecture).
    Retourne (info, zones) ; info["frames"] est le nombre exact d'images."""
    info = probe(path)
    w, h = work_size(info)
    info["work"] = (w, h)
    detector = make_detector(w, h)
    writer = _Writer(proxy_path, info["fps"], w, h, ["-crf", "24", "-preset", "veryfast", "-g", "12", "-bf", "0"])
    found = []
    try:
        for i, frame in enumerate(read_frames(path, info["fps"], w, h)):
            if cancelled is not None and cancelled():
                raise Cancelled()
            _n, faces = detector.detect(frame)
            found.append([] if faces is None else [(f[0] / w, f[1] / h, f[2] / w, f[3] / h) for f in faces.astype(float)])
            writer.write(frame)
            if progress is not None and i % 10 == 0:
                progress(min(i, info["frames"]), info["frames"])
        if not found:
            raise RuntimeError(trf("Impossible d'ouvrir la vidéo : {0}", path))
        writer.finish()
    except BaseException:
        writer.abort()
        raise
    info["frames"] = len(found)
    return info, link(found, info["fps"])


def _near(a, b):
    """Deux cadres sont-ils le même visage ? Recouvrement, ou centres proches par rapport à leur taille."""
    dx, dy = abs(a[0] + a[2] / 2 - b[0] - b[2] / 2), abs(a[1] + a[3] / 2 - b[1] - b[3] / 2)
    size = max(a[2], b[2], 1e-6), max(a[3], b[3], 1e-6)
    score = dx / size[0] + dy / size[1]
    ratio = (a[2] * a[3]) / max(b[2] * b[3], 1e-9)
    return score if score < 1.0 and 0.25 < ratio < 4 else None


class Zone:
    """Zone à flouter : une boîte par image, de `first` à `first + len(boxes) - 1`."""

    def __init__(self, first, boxes, manual=False):
        self.first, self.boxes, self.manual, self.on = int(first), np.asarray(boxes, dtype=float).reshape(-1, 4), manual, True

    @property
    def last(self):
        return self.first + len(self.boxes) - 1

    def box(self, i):
        return self.boxes[i - self.first] if self.first <= i <= self.last else None


def link(found, fps):
    """Relie les visages d'image en image ; comble les trous de moins d'une seconde et prolonge les bords."""
    gap, pad, n = max(int(GAP_S * fps), 1), max(int(round(PAD_S * fps)), 1), len(found)
    live, done = [], []                           # une piste = [(image, boîte)]
    for i, boxes in enumerate(found):
        done += [t for t in live if i - t[-1][0] > gap]
        live = [t for t in live if i - t[-1][0] <= gap]
        pairs = sorted(((s, k, j) for k, t in enumerate(live) for j, b in enumerate(boxes)
                        if (s := _near(t[-1][1], b)) is not None))
        used_t, used_b = set(), set()
        for _s, k, j in pairs:
            if k not in used_t and j not in used_b:
                live[k].append((i, boxes[j]))
                used_t.add(k)
                used_b.add(j)
        live += [[(i, b)] for j, b in enumerate(boxes) if j not in used_b]
    zones = []
    for t in sorted(done + live, key=lambda t: t[0][0]):
        at, boxes = np.array([p[0] for p in t]), np.array([p[1] for p in t], dtype=float)
        frames = np.arange(at[0], at[-1] + 1)
        full = np.column_stack([np.interp(frames, at, boxes[:, c]) for c in range(4)])
        before, after = min(pad, at[0]), min(pad, n - 1 - at[-1])
        full = np.vstack([np.repeat(full[:1], before, 0), full, np.repeat(full[-1:], after, 0)])
        zones.append(Zone(at[0] - before, full))
    return zones


def follow(proxy_path, info, first, last, box, progress=None, cancelled=None):
    """Zone manuelle suivie par OpenCV ; quand l'objet est perdu, la dernière position est gardée."""
    from video_track import track_object
    fps = info["fps"]
    points = track_object(proxy_path, first / fps * 1000, box, last / fps * 1000, "CSRT", progress=progress,
                          cancelled=cancelled)["points"]
    boxes = []
    for _t, cx, cy, w, h, ok in points:
        boxes.append((cx - w / 2, cy - h / 2, w, h) if ok else boxes[-1])
    boxes += [boxes[-1]] * (last - first + 1 - len(boxes))
    return Zone(first, boxes[:last - first + 1], manual=True)


# ---------------------------------------------------------------------- floutage
def blur(frame, boxes):
    """Floute (copie) chaque boîte et sa marge : mosaïque de 3 cases, puis lissage (avec 4 cases ou plus, le détecteur
    reconnaît encore parfois un visage). Les détails sont perdus : l'opération ne peut pas être inversée."""
    cv2 = _cv2()
    out, (fh, fw) = frame.copy(), frame.shape[:2]
    for x, y, w, h in boxes:
        x0, y0 = max(int((x - w * MARGIN) * fw), 0), max(int((y - h * MARGIN) * fh), 0)
        x1, y1 = min(int(np.ceil((x + w * (1 + MARGIN)) * fw)), fw), min(int(np.ceil((y + h * (1 + MARGIN)) * fh)), fh)
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        part = out[y0:y1, x0:x1]
        cells = 3 if part.shape[1] <= part.shape[0] else max(int(3 * part.shape[1] / part.shape[0]), 3)
        small = cv2.resize(part, (cells, max(int(cells * part.shape[0] / part.shape[1]), 1)), interpolation=cv2.INTER_AREA)
        out[y0:y1, x0:x1] = cv2.resize(small, (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR)
    return out


def active_boxes(zones, i):
    return [z.box(i) for z in zones if z.on and z.first <= i <= z.last]


def render(path, out_path, info, zones, keep_audio=False, progress=None, cancelled=None):
    """Écrit la vidéo floutée en pleine définition ; métadonnées (lieu, date, appareil) retirées."""
    if os.path.exists(out_path) and os.path.samefile(path, out_path):
        raise RuntimeError(tr("Choisissez un autre fichier que la vidéo d'origine."))
    w, h = info["width"], info["height"]
    writer = _Writer(out_path, info["fps"], w, h, ["-crf", "18", "-preset", "veryfast"],
                     path if keep_audio and info["audio"] else None)
    try:
        for i, frame in enumerate(read_frames(path, info["fps"], w, h)):
            if cancelled is not None and cancelled():
                raise Cancelled()
            boxes = active_boxes(zones, i)
            writer.write(blur(frame, boxes) if boxes else frame)
            if progress is not None and i % 10 == 0:
                progress(min(i, info["frames"]), info["frames"])
        writer.finish()
    except BaseException:
        writer.abort()
        raise
