"""OgmaLab – synchronisation de plusieurs caméras par le son (hors ligne).

Chaque vidéo est décodée en audio mono 8 kHz avec ffmpeg (fourni par imageio-ffmpeg). Le décalage entre deux
caméras est le retard qui maximise la corrélation croisée de leurs enveloppes sonores (calcul par FFT).
Convention : offset_ms d'une caméra = temps dans cette caméra quand la caméra de référence est à 0.
"""
import subprocess
import sys

import numpy as np
from scipy import signal

from i18n import tr, trf

SR = 8000              # fréquence d'échantillonnage du son décodé
ENV_RATE = 200         # enveloppe : 200 valeurs par seconde (précision 5 ms)


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
    except ImportError as exc:
        raise RuntimeError(tr("La synchronisation par le son demande imageio-ffmpeg (pip install imageio-ffmpeg).")) from exc
    return imageio_ffmpeg.get_ffmpeg_exe()


def extract_audio(path, max_seconds=None, sr=SR):
    """Signal mono float32 du fichier (vidéo ou audio) ; tableau vide s'il n'a pas de piste son."""
    cmd = [ffmpeg_exe(), "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(sr)]
    if max_seconds:
        cmd += ["-t", str(int(max_seconds))]
    cmd += ["-f", "s16le", "-"]
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    proc = subprocess.run(cmd, capture_output=True, creationflags=flags)
    if proc.returncode != 0 and not proc.stdout:
        err = proc.stderr.decode("utf-8", "replace").strip().splitlines()
        raise RuntimeError(trf("ffmpeg n'a pas pu lire le son de {0} : {1}", path, err[-1] if err else proc.returncode))
    return np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0


def envelope(x, sr=SR, rate=ENV_RATE):
    """Enveloppe d'énergie (RMS par fenêtre) centrée-réduite : robuste aux différences de micro et de volume."""
    hop = sr // rate
    n = len(x) // hop
    if n < 2:
        return np.zeros(0, dtype=np.float32)
    frames = x[: n * hop].reshape(n, hop)
    env = np.sqrt((frames ** 2).mean(axis=1))
    env = np.log1p(env * 100)
    env = env - env.mean()
    sd = env.std()
    return env / sd if sd > 0 else env


def estimate_offset(ref_env, other_env, rate=ENV_RATE, max_lag_s=None):
    """(offset_ms, confiance) : où l'enveloppe de référence commence dans l'autre enregistrement.

    offset_ms > 0 : l'autre caméra a démarré avant (son temps = temps de référence + offset).
    confiance : hauteur du pic de corrélation rapportée au deuxième pic (≥ 1,5 : alignement fiable)."""
    if len(ref_env) < rate or len(other_env) < rate:
        raise RuntimeError(tr("Son trop court ou absent pour aligner ces vidéos."))
    corr = signal.correlate(other_env, ref_env, mode="full", method="fft")
    lags = signal.correlation_lags(len(other_env), len(ref_env), mode="full")
    overlap = np.minimum(len(ref_env), np.minimum(len(other_env) - lags, len(ref_env) + lags)).clip(min=1)
    corr = corr / overlap                                   # corrélation moyenne sur la partie commune
    valid = overlap >= min(len(ref_env), len(other_env)) * 0.2
    if max_lag_s is not None:
        valid &= np.abs(lags) <= max_lag_s * rate
    corr = np.where(valid, corr, -np.inf)
    best = int(np.argmax(corr))
    peak = corr[best]
    guard = rate // 2                                       # ±0,5 s autour du pic exclus pour le 2e pic
    masked = corr.copy()
    masked[max(best - guard, 0): best + guard + 1] = -np.inf
    second = np.max(masked[np.isfinite(masked)]) if np.isfinite(masked).any() else 0.0
    confidence = float(peak / second) if second > 0 else float("inf")
    return int(round(lags[best] / rate * 1000)), confidence


def align(paths, max_seconds=600, progress=None):
    """Décalages de chaque fichier par rapport au premier : [(offset_ms, confiance)], le premier valant (0, inf)."""
    envs = []
    for i, p in enumerate(paths):
        if progress is not None:
            progress(i, len(paths))
        envs.append(envelope(extract_audio(p, max_seconds)))
    out = [(0, float("inf"))]
    for env in envs[1:]:
        out.append(estimate_offset(envs[0], env))
    if progress is not None:
        progress(len(paths), len(paths))
    return out
