# -*- coding: utf-8 -*-
"""Langue de l'interface d'OgmaLab.

Le français est la langue source : chaque texte affiché passe par `tr(texte)` (ou `trf(modèle, valeurs…)` pour les
textes construits avec des valeurs). Pour une autre langue, `translations/<code>.json` associe le texte français à
sa traduction ; un texte absent reste en français. Les leçons et l'aide sont dans `tutorials/<code>/`.

Ajouter une langue : copier `translations/en.json` sous `translations/<code>.json`, traduire les valeurs, ajouter
le code dans `LANGUAGES`, puis copier et traduire `tutorials/en/` vers `tutorials/<code>/`.
La langue est lue au premier appel (réglage utilisateur « ui/language ») et ne change qu'au redémarrage.
"""
import json
import os
import sys

LANGUAGES = {"fr": "Français", "en": "English"}
SOURCE = "fr"

_state = {"lang": None, "cat": {}}


def _base_dir():
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def _qsettings():
    from PySide6.QtCore import QSettings
    return QSettings("OgmaLab", "OgmaLab")


def saved_language():
    try:
        v = str(_qsettings().value("ui/language", SOURCE))
    except ImportError:
        v = SOURCE
    return v if v in LANGUAGES else SOURCE


def save_language(code):
    _qsettings().setValue("ui/language", code if code in LANGUAGES else SOURCE)


def set_language(code):
    """Charge le catalogue de `code` (appelé au démarrage ; les tests peuvent l'appeler directement)."""
    code = code if code in LANGUAGES else SOURCE
    cat = {}
    if code != SOURCE:
        path = os.path.join(_base_dir(), "translations", f"{code}.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                cat = {k: v for k, v in json.load(fh).items() if isinstance(v, str) and v}
    _state["lang"], _state["cat"] = code, cat


def lang():
    if _state["lang"] is None:
        set_language(saved_language())
    return _state["lang"]


def is_source():
    return lang() == SOURCE


def tr(text):
    """Traduction d'un texte fixe (le texte français lui-même s'il n'y a pas de traduction)."""
    if _state["lang"] is None:
        lang()
    if not _state["cat"] or not isinstance(text, str):
        return text
    return _state["cat"].get(text, text)


def trf(template, *values):
    """Texte construit : `template` contient {0}, {1}… (avec d'éventuels formats) remplacés par `values`."""
    return tr(template).format(*values)


def tutorials_subdir(base):
    """Dossier des leçons et de l'aide pour la langue courante (repli sur le français)."""
    code = lang()
    if code != SOURCE:
        p = os.path.join(base, code)
        if os.path.isdir(p):
            return p
    return base


def ai_language_instruction():
    """Consigne ajoutée aux invites d'IA (tuteur, assistant) pour répondre dans la langue choisie."""
    return "" if is_source() else f"\nAnswer in {LANGUAGES[lang()]}, whatever the language of the question."


def decimal_sep():
    return "," if lang() == "fr" else "."
