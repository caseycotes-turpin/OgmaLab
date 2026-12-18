"""OgmaLab – suivi automatique d'un objet dans une vidéo (hors ligne, OpenCV).

L'utilisateur encadre l'objet sur une image ; un traqueur OpenCV (CSRT : précis ; KCF : rapide) le suit image par
image. Les positions sont rangées en coordonnées NORMALISÉES (0..1, comme les dessins d'annotation) avec le temps
en ms, ce qui les rend indépendantes de la taille d'affichage.
"""
import math

import numpy as np
import pandas as pd

from i18n import tr, trf

TRACKERS = {"CSRT": tr("Précis (CSRT)"), "KCF": tr("Rapide (KCF)")}


def _cv2():
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError(tr("Le suivi automatique demande OpenCV (pip install opencv-contrib-python).")) from exc
    return cv2


def _make_tracker(cv2, method):
    if method == "KCF":
        maker = getattr(cv2, "TrackerKCF_create", None) or getattr(getattr(cv2, "legacy", None), "TrackerKCF_create", None)
    else:
        maker = getattr(cv2, "TrackerCSRT_create", None) or getattr(getattr(cv2, "legacy", None), "TrackerCSRT_create", None)
    if maker is None:
        raise RuntimeError(trf("Le traqueur {0} n'est pas disponible dans cette version d'OpenCV.", method))
    return maker()


def video_info(path):
    """{'fps', 'frames', 'width', 'height', 'duration_ms'} d'un fichier vidéo."""
    cv2 = _cv2()
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise RuntimeError(trf("Impossible d'ouvrir la vidéo : {0}", path))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        return {"fps": float(fps), "frames": frames, "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                "duration_ms": int(frames / fps * 1000) if fps else 0}
    finally:
        cap.release()


def track_object(path, start_ms, box, end_ms=None, method="CSRT", every=1, progress=None, cancelled=None):
    """Suit l'objet encadré par box = (x, y, w, h) normalisés, à partir de start_ms.

    Retourne {"fps", "width", "height", "points": [[t_ms, cx, cy, w, h, trouvé]]}, centre et taille normalisés.
    every : n'enregistre qu'une image sur « every » (le traqueur voit toutes les images).
    progress(i, n) et cancelled() sont appelés pendant le calcul."""
    cv2 = _cv2()
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise RuntimeError(trf("Impossible d'ouvrir la vidéo : {0}", path))
    try:
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        width, height = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        first = int(round(start_ms / 1000 * fps))
        last = n_frames - 1 if end_ms is None else min(int(round(end_ms / 1000 * fps)), n_frames - 1)
        if last <= first:
            raise RuntimeError(tr("L'intervalle à suivre est vide."))
        cap.set(cv2.CAP_PROP_POS_FRAMES, first)
        ok, frame = cap.read()
        if not ok:
            raise RuntimeError(tr("Impossible de lire l'image de départ."))
        height, width = frame.shape[:2]
        x, y, w, h = box
        rect = (int(x * width), int(y * height), max(int(w * width), 4), max(int(h * height), 4))
        tracker = _make_tracker(cv2, method)
        tracker.init(frame, rect)
        points = [[int(first / fps * 1000), x + w / 2, y + h / 2, w, h, 1]]
        total = last - first
        for k in range(1, total + 1):
            if cancelled is not None and cancelled():
                break
            ok, frame = cap.read()
            if not ok:
                break
            found, r = tracker.update(frame)
            if k % max(int(every), 1) == 0 or k == total:
                t = int((first + k) / fps * 1000)
                if found:
                    rx, ry, rw, rh = r
                    points.append([t, (rx + rw / 2) / width, (ry + rh / 2) / height, rw / width, rh / height, 1])
                else:
                    points.append([t, None, None, None, None, 0])
            if progress is not None and (k % 10 == 0 or k == total):
                progress(k, total)
        return {"fps": float(fps), "width": width, "height": height, "points": points}
    finally:
        cap.release()


def position_at(points, t_ms):
    """Dernière position trouvée à t_ms ou avant (pour l'affichage pendant la lecture), ou None."""
    if not points or t_ms < points[0][0] or t_ms > points[-1][0] + 500:
        return None
    lo, hi = 0, len(points) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if points[mid][0] <= t_ms:
            lo = mid
        else:
            hi = mid - 1
    for i in range(lo, max(lo - 5, -1), -1):
        if points[i][5]:
            return points[i]
    return None


def trajectory_frame(track, label="", translate=True):
    """Tableau de la trajectoire : temps, position (pixels et 0–1), vitesse, distance cumulée, détection.
    translate : noms de colonnes dans la langue de l'interface (sinon noms internes, utilisés par summary)."""
    pts = track["points"]
    w_px, h_px = track["width"], track["height"]
    rows, prev, dist = [], None, 0.0
    for t, cx, cy, bw, bh, found in pts:
        speed = None
        if found and prev is not None:
            dx, dy = (cx - prev[1]) * w_px, (cy - prev[2]) * h_px
            step = math.hypot(dx, dy)
            dt = (t - prev[0]) / 1000
            dist += step
            speed = step / dt if dt > 0 else None
        rows.append({
            "temps_s": round(t / 1000, 3),
            "x_px": None if not found else round(cx * w_px, 1), "y_px": None if not found else round(cy * h_px, 1),
            "x_norm": None if not found else round(cx, 5), "y_norm": None if not found else round(cy, 5),
            "largeur_px": None if not found else round(bw * w_px, 1),
            "hauteur_px": None if not found else round(bh * h_px, 1),
            "vitesse_px_s": None if speed is None else round(speed, 2),
            "distance_px": round(dist, 1), "detecte": int(found)})
        if found:
            prev = (t, cx, cy)
    frame = pd.DataFrame(rows)
    if label:
        frame.insert(0, "piste", label)
    if translate:
        frame.columns = [tr(c) for c in frame.columns]
    return frame


COLUMN_LABELS = [tr("piste"), tr("temps_s"), tr("x_px"), tr("y_px"), tr("x_norm"), tr("y_norm"), tr("largeur_px"),
                 tr("hauteur_px"), tr("vitesse_px_s"), tr("distance_px"), tr("detecte")]


def summary(track):
    """Résumé chiffré d'une piste : durée, taux de détection, distance, vitesse moyenne et maximale (px/s)."""
    df = trajectory_frame(track, translate=False)
    if df.empty:
        return {}
    speeds = df["vitesse_px_s"].dropna()
    return {"duree_s": float(df["temps_s"].iloc[-1] - df["temps_s"].iloc[0]),
            "detection_pct": float(100 * df["detecte"].mean()),
            "distance_px": float(df["distance_px"].iloc[-1]),
            "vitesse_moy": float(speeds.mean()) if len(speeds) else float("nan"),
            "vitesse_max": float(speeds.max()) if len(speeds) else float("nan")}


def smooth_points(points, window=5):
    """Lissage par moyenne glissante centrée des positions trouvées (réduit le tremblement du cadre)."""
    if window <= 1 or len(points) < window:
        return points
    arr = np.array([[p[1] if p[5] else np.nan, p[2] if p[5] else np.nan] for p in points], dtype=float)
    out = pd.DataFrame(arr).rolling(window, center=True, min_periods=1).mean().to_numpy()
    return [[p[0], float(out[i, 0]) if p[5] else None, float(out[i, 1]) if p[5] else None, p[3], p[4], p[5]]
            for i, p in enumerate(points)]
