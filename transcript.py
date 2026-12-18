"""OgmaLab – synchronisation d'une transcription (verbatim) avec son média.

Un verbatim est un document texte dont les lignes commencent par un horodatage « [MM:SS] » (ou « [H:MM:SS] »).
Les segments Whisper enregistrés (start_ms, end_ms) donnent la précision à la milliseconde ; sans eux (verbatims
créés avant cette version), la seconde de l'horodatage suffit.
"""
import bisect
import re

from db_manager import utf16_len

STAMP = re.compile(r"^\s*\[(?:(\d+):)?(\d+):(\d{2})\]")
LAST_LINE_MS = 5000          # durée attribuée à la dernière ligne quand on ne connaît pas sa fin


def stamp_ms(line):
    """Horodatage en ms au début d'une ligne, ou None."""
    m = STAMP.match(line)
    if not m:
        return None
    h, mnt, s = int(m.group(1) or 0), int(m.group(2)), int(m.group(3))
    return ((h * 60 + mnt) * 60 + s) * 1000


def format_stamp(ms):
    s = max(int(ms), 0) // 1000
    h, rest = divmod(s, 3600)
    return f"[{h}:{rest // 60:02d}:{rest % 60:02d}]" if h else f"[{rest // 60:02d}:{rest % 60:02d}]"


def line_timings(content, segments=(), media_duration=None):
    """Une entrée par ligne horodatée : (début_ms, fin_ms, pos_début, pos_fin), positions QTextCursor (UTF-16).

    segments : [(start_ms, end_ms)] de Whisper, dans l'ordre ; ils précisent la seconde de chaque ligne.
    La fin d'une ligne est le début de la suivante (la parole continue jusqu'au prochain horodatage)."""
    segs = sorted((int(a), None if b is None else int(b)) for a, b in segments)
    lines, pos16 = [], 0
    for line in (content or "").split("\n"):
        ms = stamp_ms(line)
        n16 = utf16_len(line)
        if ms is not None:
            lines.append([ms, None, pos16, pos16 + n16])
        pos16 += n16 + 1
    k = 0
    for entry in lines:                       # appariement avec les segments Whisper de la même seconde
        sec = entry[0] // 1000
        j = k
        while j < len(segs) and segs[j][0] // 1000 < sec:
            j += 1
        if j < len(segs) and segs[j][0] // 1000 == sec:
            entry[0], entry[1] = segs[j]
            k = j + 1
    out = []
    for i, (start, seg_end, a, b) in enumerate(lines):
        if i + 1 < len(lines):
            end = max(lines[i + 1][0], start + 1)
        elif seg_end is not None:
            end = seg_end
        else:
            end = start + LAST_LINE_MS
        if media_duration:
            end = min(end, max(int(media_duration), start + 1))
        out.append((start, max(end, start + 1), a, b))
    return out


class TranscriptIndex:
    """Recherches rapides temps ↔ position dans un verbatim."""

    def __init__(self, timings):
        self.timings = timings
        self._starts = [t[0] for t in timings]
        self._pos = [t[2] for t in timings]

    def __bool__(self):
        return bool(self.timings)

    def line_at_time(self, ms):
        """Indice de la ligne en cours à ce moment, ou -1 avant la première."""
        i = bisect.bisect_right(self._starts, ms) - 1
        if i < 0 or ms >= self.timings[i][1]:
            return -1
        return i

    def line_at_pos(self, pos):
        """Indice de la ligne horodatée qui contient (ou précède) cette position du texte, ou -1."""
        return bisect.bisect_right(self._pos, pos) - 1

    def time_at_pos(self, pos):
        i = self.line_at_pos(pos)
        return self.timings[i][0] if i >= 0 else None

    def span_for_positions(self, start_pos, end_pos):
        """Intervalle de temps (début, fin) couvert par un extrait codé du verbatim, ou None."""
        i = self.line_at_pos(start_pos)
        j = self.line_at_pos(max(end_pos - 1, start_pos))
        if i < 0 or j < 0:
            return None
        return self.timings[i][0], self.timings[j][1]
