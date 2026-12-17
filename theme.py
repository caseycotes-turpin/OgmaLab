# -*- coding: utf-8 -*-
"""Thème de l'interface (clair / sombre / système) et réglages d'affichage propres à l'utilisateur.

Le module garde l'état du thème courant pour les parties sans Qt (graphiques matplotlib, HTML des résultats) :
`color(nom)` renvoie la couleur sémantique adaptée au thème, `is_dark()` dit si le thème sombre est actif.
`apply_theme(app, nom)` applique la palette Qt (style Fusion) et le style des graphiques.
"""
import matplotlib

THEMES = ["Clair", "Sombre", "Système"]

_COLORS = {
    #               clair       sombre
    "text":        ("#222222", "#E6E6E6"),
    "strong":      ("#111111", "#F2F2F2"),
    "muted":       ("#555555", "#A8A8A8"),
    "faint":       ("#777777", "#8A8A8A"),
    "accent":      ("#2E6DB4", "#6FA8E8"),
    "title":       ("#1F4E79", "#8CB8EC"),
    "ok":          ("#2E7D32", "#6CC070"),
    "error":       ("#C0392B", "#F07167"),
    "warn":        ("#B45309", "#F0A04B"),
    "busy":        ("#E07B39", "#F0A04B"),
    "disabled":    ("#AAAAAA", "#6E6E6E"),
    "view_bg":     ("#FFFFFF", "#1E1E1E"),
    "scene_bg":    ("#E9E9E9", "#2B2B2B"),
    "grid":        ("#E3E3E3", "#3A3A3A"),
    "trace":       ("#1F3A5F", "#9CC3F0"),
    "bad":         ("#C44E52", "#F07167"),
    "memo_bg":     ("#FFFDE7", "#2F2B1C"),
    "memo_text":   ("#222222", "#EDE6C8"),
    "highlight":   ("#B2EBF2", "#1F5F66"),
    "th_bg":       ("#E8EEF6", "#2A3442"),
    "th_border":   ("#9FB3CC", "#4A5A70"),
    "td_border":   ("#C8D3E0", "#3E4856"),
    "tutor_hl":    ("#FF8C00", "#FFB347"),
}

_state = {"dark": False}


def is_dark():
    return _state["dark"]


def color(name):
    light, dark = _COLORS[name]
    return dark if _state["dark"] else light


def _system_prefers_dark(app):
    try:
        from PySide6.QtCore import Qt
        return app.styleHints().colorScheme() == Qt.ColorScheme.Dark
    except AttributeError:
        return False


def apply_theme(app, name):
    """Applique le thème à toute l'application ; renvoie True si le thème sombre est actif."""
    from PySide6.QtGui import QColor, QPalette

    dark = name == "Sombre" or (name == "Système" and _system_prefers_dark(app))
    _state["dark"] = dark
    app.setStyle("Fusion")
    if dark:
        pal = QPalette()
        base, window, text = QColor("#1E1E1E"), QColor("#2B2B2B"), QColor("#E6E6E6")
        for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
            pal.setColor(group, QPalette.ColorRole.Window, window)
            pal.setColor(group, QPalette.ColorRole.WindowText, text)
            pal.setColor(group, QPalette.ColorRole.Base, base)
            pal.setColor(group, QPalette.ColorRole.AlternateBase, QColor("#262626"))
            pal.setColor(group, QPalette.ColorRole.ToolTipBase, QColor("#3A3A3A"))
            pal.setColor(group, QPalette.ColorRole.ToolTipText, text)
            pal.setColor(group, QPalette.ColorRole.PlaceholderText, QColor("#8A8A8A"))
            pal.setColor(group, QPalette.ColorRole.Text, text)
            pal.setColor(group, QPalette.ColorRole.Button, QColor("#333333"))
            pal.setColor(group, QPalette.ColorRole.ButtonText, text)
            pal.setColor(group, QPalette.ColorRole.BrightText, QColor("#FF6B6B"))
            pal.setColor(group, QPalette.ColorRole.Link, QColor("#6FA8E8"))
            pal.setColor(group, QPalette.ColorRole.Highlight, QColor("#2E6DB4"))
            pal.setColor(group, QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
            pal.setColor(group, QPalette.ColorRole.Light, QColor("#3C3C3C"))
            pal.setColor(group, QPalette.ColorRole.Midlight, QColor("#353535"))
            pal.setColor(group, QPalette.ColorRole.Mid, QColor("#2A2A2A"))
            pal.setColor(group, QPalette.ColorRole.Dark, QColor("#1A1A1A"))
            pal.setColor(group, QPalette.ColorRole.Shadow, QColor("#000000"))
        dis = QPalette.ColorGroup.Disabled
        for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
            pal.setColor(dis, role, QColor("#6E6E6E"))
        pal.setColor(dis, QPalette.ColorRole.Window, window)
        pal.setColor(dis, QPalette.ColorRole.Base, QColor("#252525"))
        pal.setColor(dis, QPalette.ColorRole.Button, QColor("#2E2E2E"))
        app.setPalette(pal)
    else:
        app.setPalette(app.style().standardPalette())
    _apply_matplotlib(dark)
    return dark


def _apply_matplotlib(dark):
    rc = matplotlib.rcParams
    if dark:
        rc.update({"figure.facecolor": "#1E1E1E", "axes.facecolor": "#1E1E1E", "savefig.facecolor": "#1E1E1E",
                   "axes.edgecolor": "#A8A8A8", "axes.labelcolor": "#E6E6E6", "text.color": "#E6E6E6",
                   "xtick.color": "#C8C8C8", "ytick.color": "#C8C8C8", "grid.color": "#3A3A3A",
                   "legend.facecolor": "#2B2B2B", "legend.edgecolor": "#555555"})
    else:
        rc.update({"figure.facecolor": "white", "axes.facecolor": "white", "savefig.facecolor": "white",
                   "axes.edgecolor": "black", "axes.labelcolor": "black", "text.color": "black",
                   "xtick.color": "black", "ytick.color": "black", "grid.color": "#b0b0b0",
                   "legend.facecolor": "inherit", "legend.edgecolor": "0.8"})


def results_css(for_export=False):
    """Feuille de style des résultats ; l'export HTML garde toujours le thème clair (impression)."""
    dark = _state["dark"] and not for_export

    def c(name):
        return _COLORS[name][1 if dark else 0]
    return f"""
body {{ font-family: 'Segoe UI', Arial, sans-serif; font-size: 10pt; color: {c('text')}; }}
h2 {{ color: {c('title')}; margin-top: 18px; margin-bottom: 2px; }}
h3 {{ color: {c('accent')}; margin-top: 10px; margin-bottom: 2px; }}
.meta {{ color: {c('faint')}; font-size: 8pt; }}
.ttl {{ font-weight: bold; margin-top: 10px; }}
table.st {{ border-collapse: collapse; margin-bottom: 4px; }}
table.st th {{ background: {c('th_bg')}; border: 1px solid {c('th_border')}; padding: 3px 6px; font-weight: 600; }}
table.st td {{ border: 1px solid {c('td_border')}; padding: 3px 6px; }}
td.num {{ text-align: right; }}
.note {{ color: {c('muted')}; font-size: 8.5pt; }}
.links {{ margin-top: 8px; }}
a {{ color: {c('accent')}; text-decoration: none; font-weight: 600; }}
"""


def interp_color(role, for_export=False):
    dark = _state["dark"] and not for_export
    key = {"warn": "warn", "apa": "title", "learn": "muted", "detail": "text"}.get(role, "strong")
    return _COLORS[key][1 if dark else 0]


# ====================================================================== réglages de l'utilisateur
def _qsettings():
    from PySide6.QtCore import QSettings
    return QSettings("OgmaLab", "OgmaLab")


def saved_theme():
    v = str(_qsettings().value("ui/theme", "Clair"))
    return v if v in THEMES else "Clair"


def save_theme(name):
    _qsettings().setValue("ui/theme", name)
