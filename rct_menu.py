"""OgmaLab – menu « Analyse › Essais cliniques » de l'espace quantitatif : boîtes de dialogue → rct_stats."""
from i18n import tr, trf  # noqa: E402,F401
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QLabel, QMessageBox, QSpinBox, QVBoxLayout,
)

import quant_stats as qs
import rct_stats as rs
import theme

T_SAMPLE = tr("Taille d'échantillon")
T_CONSORT = tr("Diagramme CONSORT")
T_TABLE1 = tr("Tableau 1 (caractéristiques initiales)")
T_CONT = tr("Critère continu (ANCOVA)")
T_BIN = tr("Critère binaire (risques)")
T_CROSS = tr("Essai croisé 2×2")
T_CLUSTER = tr("Essai randomisé en grappes")
T_LONG = tr("Suivi longitudinal (bras × temps)")
T_NI = tr("Non-infériorité / équivalence")
T_SUB = tr("Analyse en sous-groupes")
T_SURV = tr("Analyse de survie (Kaplan-Meier, Cox)")

_POP = [rs.POPULATIONS["itt"], rs.POPULATIONS["pp"]]
_MISS = [rs.MISSING["cc"], rs.MISSING["mi"]]
_ARM = {"key": "arm", "label": tr("Bras de randomisation")}
_REF = ("line", "ref", tr("Bras de référence (valeur ou étiquette ; vide = le premier)"), "")


def _pop(v):
    return "pp" if v["pop"] == rs.POPULATIONS["pp"] else "itt"


def _miss(v):
    return "mi" if v["miss"] == rs.MISSING["mi"] else "cc"


class SampleSizeDialog(QDialog):
    """Calcul de taille d'échantillon (pas besoin de jeu de données)."""

    def __init__(self, parent, memory, help_provider=None):
        super().__init__(parent)
        self.setWindowTitle(T_SAMPLE)
        self.resize(480, 520)
        m = memory or {}
        lay = QVBoxLayout(self)
        intro = QLabel(tr("Combien de participants faut-il pour détecter l'effet visé ? Bras 1 = contrôle, bras 2 = intervention."))
        intro.setWordWrap(True)
        intro.setStyleSheet(f"color:{theme.color('muted')}")
        lay.addWidget(intro)
        f = QFormLayout()
        self.outcome = QComboBox()
        self.outcome.addItems([tr("Moyenne (variable continue)"), tr("Proportion (événement oui/non)")])
        self.outcome.setCurrentIndex(int(m.get("outcome", 0)))
        f.addRow(tr("Type de critère"), self.outcome)
        self.design = QComboBox()
        self.design.addItems([tr("Supériorité (test bilatéral)"), tr("Non-infériorité (test unilatéral)")])
        self.design.setCurrentIndex(int(m.get("design", 0)))
        f.addRow(tr("Plan"), self.design)

        def spin(key, default, lo, hi, dec, step):
            w = QDoubleSpinBox()
            w.setRange(lo, hi)
            w.setDecimals(dec)
            w.setSingleStep(step)
            w.setValue(float(m.get(key, default)))
            return w
        self.delta = spin("delta", 3.0, -1e6, 1e6, 2, 0.5)
        self.sd = spin("sd", 6.0, 0.0001, 1e6, 2, 0.5)
        self.p1 = spin("p1", 0.30, 0.001, 0.999, 3, 0.05)
        self.p2 = spin("p2", 0.45, 0.001, 0.999, 3, 0.05)
        self.margin = spin("margin", 2.0, 0.0, 1e6, 3, 0.5)
        self.alpha = spin("alpha", 0.05, 0.001, 0.2, 3, 0.005)
        self.power = spin("power", 0.80, 0.5, 0.99, 2, 0.05)
        self.ratio = spin("ratio", 1.0, 0.1, 10, 2, 0.5)
        self.dropout = spin("dropout", 0.15, 0.0, 0.8, 2, 0.05)
        self.cluster = QSpinBox()
        self.cluster.setRange(1, 10000)
        self.cluster.setValue(int(m.get("cluster", 1)))
        self.icc = spin("icc", 0.0, 0.0, 0.9, 3, 0.01)
        self.rows = {}
        for key, lab, w in (("delta", tr("Différence attendue entre les moyennes"), self.delta), ("sd", tr("Écart type du critère"), self.sd),
                            ("p1", tr("Proportion attendue, contrôle"), self.p1), ("p2", tr("Proportion attendue, intervention"), self.p2),
                            ("margin", tr("Marge de non-infériorité"), self.margin), ("alpha", "α", self.alpha),
                            ("power", tr("Puissance (1 − β)"), self.power), ("ratio", tr("Ratio d'allocation (intervention : contrôle)"), self.ratio),
                            ("dropout", tr("Taux d'abandon anticipé (0 à 1)"), self.dropout),
                            ("cluster", tr("Taille moyenne des grappes (1 = pas de grappes)"), self.cluster),
                            ("icc", tr("Corrélation intra-grappe (CCI)"), self.icc)):
            f.addRow(lab, w)
            self.rows[key] = (f.labelForField(w), w)
        lay.addLayout(f)
        self.outcome.currentIndexChanged.connect(self._sync)
        self.design.currentIndexChanged.connect(self._sync)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        if help_provider is not None and help_provider.has(T_SAMPLE):
            b = bb.addButton(tr("❓ Quand utiliser ce test ?"), QDialogButtonBox.ButtonRole.HelpRole)
            b.clicked.connect(lambda: help_provider.show(self, T_SAMPLE))
        lay.addWidget(bb)
        self._sync()

    def _sync(self):
        mean = self.outcome.currentIndex() == 0
        ni = self.design.currentIndex() == 1
        for key, visible in (("delta", mean), ("sd", mean), ("p1", not mean), ("p2", not mean), ("margin", ni)):
            lab, w = self.rows[key]
            lab.setVisible(visible)
            w.setVisible(visible)

    def values(self):
        return {"outcome": self.outcome.currentIndex(), "design": self.design.currentIndex(), "delta": self.delta.value(),
                "sd": self.sd.value(), "p1": self.p1.value(), "p2": self.p2.value(), "margin": self.margin.value(),
                "alpha": self.alpha.value(), "power": self.power.value(), "ratio": self.ratio.value(),
                "dropout": self.dropout.value(), "cluster": self.cluster.value(), "icc": self.icc.value()}


def build_menu(ws, analysis_menu):
    """Ajoute le sous-menu « Essais cliniques » au menu Analyse de l'espace quantitatif ws."""
    m = analysis_menu.addMenu(tr("Essais cliniques"))
    ws._act(m, T_SAMPLE + "…", lambda: sample_size(ws))
    ws._act(m, T_CONSORT + "…", lambda: consort(ws))
    ws._act(m, T_TABLE1 + "…", lambda: table1(ws))
    m.addSeparator()
    ws._act(m, T_CONT + "…", lambda: continuous(ws))
    ws._act(m, T_BIN + "…", lambda: binary(ws))
    ws._act(m, T_SURV + "…", lambda: survival(ws))
    m.addSeparator()
    ws._act(m, T_LONG + "…", lambda: longitudinal(ws))
    ws._act(m, T_SUB + "…", lambda: subgroups(ws))
    ws._act(m, T_NI + "…", lambda: noninferiority(ws))
    ws._act(m, T_CROSS + "…", lambda: crossover(ws))
    ws._act(m, T_CLUSTER + "…", lambda: cluster(ws))
    return m


def sample_size(ws):
    dlg = SampleSizeDialog(ws, ws.memory.get(T_SAMPLE), ws.help_provider)
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return
    v = dlg.values()
    ws.memory[T_SAMPLE] = v
    try:
        res = rs.sample_size(outcome="mean" if v["outcome"] == 0 else "prop",
                             design="superiority" if v["design"] == 0 else "noninferiority", delta=v["delta"], sd=v["sd"],
                             p1=v["p1"], p2=v["p2"], margin=v["margin"], alpha=v["alpha"], power=v["power"], ratio=v["ratio"],
                             dropout=v["dropout"], cluster_size=v["cluster"], icc=v["icc"])
    except qs.AnalysisError as e:
        QMessageBox.warning(ws, T_SAMPLE, str(e))
        return
    ws.add_result(res, tr("Calcul a priori (aucun jeu de données)"))


def consort(ws):
    v = ws._dialog(T_CONSORT, [_ARM, {"key": "out", "label": tr("Critère principal (manquant = perdu de vue)")},
                               {"key": "adh", "label": tr("Adhésion à l'intervention (1 = reçue ; facultatif)"), "numeric": True}],
                   [("double", "assessed", tr("Personnes évaluées pour l'éligibilité (0 = non rapporté)"), 0, 0, 1e7, 0),
                    ("double", "excluded", tr("Personnes exclues avant randomisation"), 0, 0, 1e7, 0),
                    ("line", "reasons", tr("Motifs d'exclusion (texte court)"), "")])
    if v:
        ws.run(rs.consort, arm=v["arm"], outcome=v["out"], adherence=v["adh"], assessed=int(v["assessed"]),
               excluded=int(v["excluded"]), reasons=v["reasons"])


def table1(ws):
    stats_ = [tr("Automatique (médiane si asymétrique)"), tr("Moyenne (ÉT)"), tr("Médiane [É.I.Q.]")]
    v = ws._dialog(T_TABLE1, [_ARM, {"key": "vars", "label": tr("Caractéristiques initiales"), "multi": True}],
                   [("combo", "stat", tr("Variables continues"), stats_, stats_[0])])
    if v:
        ws.run(rs.table1, arm=v["arm"], variables=v["vars"],
               stat={stats_[0]: "auto", stats_[1]: "mean", stats_[2]: "median"}[v["stat"]])


def continuous(ws):
    v = ws._dialog(T_CONT, [{"key": "out", "label": tr("Critère de jugement (continu)"), "numeric": True}, _ARM,
                            {"key": "base", "label": tr("Mesure initiale du critère (ANCOVA ; facultatif)"), "numeric": True},
                            {"key": "covs", "label": tr("Autres covariables d'ajustement"), "multi": True},
                            {"key": "pp", "label": tr("Adhésion au protocole (1 = oui ; analyse per protocole)"), "numeric": True}],
                   [_REF, ("combo", "pop", tr("Population d'analyse"), _POP, _POP[0]),
                    ("combo", "miss", tr("Données manquantes"), _MISS, _MISS[0]),
                    ("double", "conf", tr("Niveau de confiance (%)"), 95, 50, 99.9, 1)])
    if v:
        ws.run(rs.outcome_continuous, outcome=v["out"], arm=v["arm"], reference=v["ref"], baseline=v["base"],
               covariates=v["covs"], population=_pop(v), pp_var=v["pp"], missing=_miss(v), conf=v["conf"])


def binary(ws):
    v = ws._dialog(T_BIN, [{"key": "out", "label": tr("Critère de jugement (oui/non)")}, _ARM,
                           {"key": "covs", "label": tr("Covariables (rapport de cotes ajusté ; facultatif)"), "multi": True},
                           {"key": "pp", "label": tr("Adhésion au protocole (1 = oui ; analyse per protocole)"), "numeric": True}],
                   [("line", "event", tr("Valeur de l'événement (ex. 1 ou Oui)"), "1"), _REF,
                    ("combo", "fav", tr("L'événement est"), [tr("favorable (guérison, rémission…)"), tr("défavorable (décès, rechute…)")],
                     tr("favorable (guérison, rémission…)")),
                    ("combo", "pop", tr("Population d'analyse"), _POP, _POP[0]),
                    ("combo", "miss", tr("Données manquantes"), _MISS, _MISS[0]),
                    ("double", "conf", tr("Niveau de confiance (%)"), 95, 50, 99.9, 1)])
    if v:
        ws.run(rs.outcome_binary, outcome=v["out"], arm=v["arm"], event=v["event"], reference=v["ref"],
               favourable=v["fav"] == tr("favorable (guérison, rémission…)"), covariates=v["covs"], population=_pop(v),
               pp_var=v["pp"], missing=_miss(v), conf=v["conf"])


def survival(ws):
    v = ws._dialog(T_SURV, [{"key": "time", "label": tr("Durée de suivi"), "numeric": True},
                            {"key": "event", "label": tr("Événement survenu (sinon : censuré)")}, _ARM,
                            {"key": "covs", "label": tr("Covariables du modèle de Cox (facultatif)"), "multi": True}],
                   [("line", "ev", tr("Valeur de l'événement (ex. 1)"), "1"), _REF])
    if v:
        ws.run(rs.survival, time=v["time"], event=v["event"], arm=v["arm"], event_value=v["ev"], reference=v["ref"],
               covariates=v["covs"])


def longitudinal(ws):
    v = ws._dialog(T_LONG, [{"key": "meas", "label": tr("Mesures répétées du critère (dans l'ordre chronologique)"), "multi": True,
                             "numeric": True}, _ARM],
                   [_REF, ("line", "labels", tr("Noms des temps (séparés par ; ex. Initial;6 sem.;12 sem.)"), "")])
    if v:
        ws.run(rs.longitudinal, measures=v["meas"], arm=v["arm"], reference=v["ref"], time_labels=v["labels"])


def subgroups(ws):
    types = [tr("Moyenne (variable continue)"), tr("Proportion (événement oui/non)")]
    v = ws._dialog(T_SUB, [{"key": "out", "label": tr("Critère de jugement")}, _ARM,
                           {"key": "subs", "label": tr("Variables de sous-groupe (catégorielles)"), "multi": True}],
                   [("combo", "type", tr("Type de critère"), types, types[0]),
                    ("line", "event", tr("Valeur de l'événement (critère oui/non)"), "1"), _REF])
    if v:
        ws.run(rs.subgroups, outcome=v["out"], arm=v["arm"], subgroup_vars=v["subs"], reference=v["ref"],
               outcome_type="mean" if v["type"] == types[0] else "prop", event=v["event"])


def noninferiority(ws):
    kinds = [tr("Non-infériorité"), tr("Équivalence")]
    types = [tr("Moyenne (variable continue)"), tr("Proportion (événement oui/non)")]
    better = [tr("Une valeur plus élevée"), tr("Une valeur plus faible")]
    v = ws._dialog(T_NI, [{"key": "out", "label": tr("Critère de jugement")}, _ARM],
                   [("combo", "kind", tr("Hypothèse"), kinds, kinds[0]),
                    ("combo", "type", tr("Type de critère"), types, types[0]),
                    ("line", "ctrl", tr("Bras de contrôle (référence)"), ""), ("line", "trt", tr("Bras de l'intervention évaluée"), ""),
                    ("double", "margin", tr("Marge (unité du critère ; points de % pour une proportion)"), 2, 0.0001, 1e6, 3),
                    ("combo", "better", tr("Quelle valeur est meilleure ?"), better, better[0]),
                    ("line", "event", tr("Valeur de l'événement (critère oui/non)"), "1"),
                    ("double", "conf", tr("Niveau de confiance bilatéral (%)"), 95, 80, 99.9, 1)])
    if v:
        ws.run(rs.noninferiority, outcome=v["out"], arm=v["arm"], control=v["ctrl"], treatment=v["trt"], margin=v["margin"],
               higher_better=v["better"] == better[0], kind="ni" if v["kind"] == kinds[0] else "eq",
               outcome_type="mean" if v["type"] == types[0] else "prop", event=v["event"], conf=v["conf"])


def crossover(ws):
    v = ws._dialog(T_CROSS, [{"key": "seq", "label": tr("Séquence (ex. AB / BA)")},
                             {"key": "p1", "label": tr("Mesure de la période 1"), "numeric": True},
                             {"key": "p2", "label": tr("Mesure de la période 2"), "numeric": True}],
                   [("line", "ab", tr("Valeur de la séquence « A puis B » (vide = la première)"), ""),
                    ("line", "la", tr("Nom du traitement A"), "A"), ("line", "lb", tr("Nom du traitement B"), "B")])
    if v:
        ws.run(rs.crossover, sequence=v["seq"], seq_ab=v["ab"], period1=v["p1"], period2=v["p2"],
               label_a=v["la"] or "A", label_b=v["lb"] or "B")


def cluster(ws):
    v = ws._dialog(T_CLUSTER, [{"key": "out", "label": tr("Critère de jugement (continu)"), "numeric": True}, _ARM,
                               {"key": "cl", "label": tr("Grappe (école, clinique…)")},
                               {"key": "covs", "label": tr("Covariables (facultatif)"), "multi": True}],
                   [_REF])
    if v:
        ws.run(rs.cluster_trial, outcome=v["out"], arm=v["arm"], cluster=v["cl"], reference=v["ref"], covariates=v["covs"])
