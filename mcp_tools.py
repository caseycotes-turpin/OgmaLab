"""OgmaLab – outils exposés aux assistants IA externes par le protocole MCP (Model Context Protocol).

L'accès est désactivé par défaut et se règle projet par projet (fenêtre « Assistant IA externe (MCP) »). Chaque
outil appartient à une catégorie de permission ; un outil dont la catégorie n'est pas autorisée n'est ni listé ni
exécutable. Aucun outil ne modifie le projet : les suggestions de codage attendent la validation de l'utilisateur
dans OgmaLab. Les statistiques sont calculées par OgmaLab lui-même et ne renvoient jamais les données ligne par ligne.

Ce module ne dépend pas de Qt : il reçoit une connexion DatabaseManager propre au fil du serveur.
"""
from i18n import tr, trf  # noqa: E402,F401
import html
import json
import re

from db_manager import anchor_segment, format_citation
import quant_data as qd
import quant_stats as qs

PERM_STRUCTURE, PERM_TEXT, PERM_STATS, PERM_BIB, PERM_SUGGEST = "structure", "text", "stats", "bibliography", "suggest"
PERMISSIONS = {
    PERM_STRUCTURE: tr("Structure du projet : noms des documents et des thèmes, nombre d'extraits codés"),
    PERM_TEXT: tr("Texte des documents, extraits codés, notes des annotations et recherche dans les textes"),
    PERM_STATS: tr("Statistiques calculées par OgmaLab (résultats agrégés, jamais les lignes de données)"),
    PERM_BIB: tr("Bibliographie (références)"),
    PERM_SUGGEST: tr("Suggestions de codage, à accepter ou refuser une par une dans OgmaLab"),
}
DEFAULT_PERMS = {PERM_STRUCTURE: True, PERM_TEXT: False, PERM_STATS: True, PERM_BIB: True, PERM_SUGGEST: False}
MAX_OUTPUT = 60_000
MAX_DISTINCT = 50          # au-delà, une variable ressemble à un identifiant : pas de tableau de fréquences

ANALYSES = {
    "descriptives": tr("statistiques descriptives (variables)"),
    "frequencies": tr("fréquences (variables)"),
    "crosstabs": tr("tableau croisé et khi-deux (row, column)"),
    "ttest_one": tr("test t à un échantillon (variables, test_value)"),
    "ttest_independent": tr("test t pour échantillons indépendants (variables, group, group_values = [a, b])"),
    "ttest_paired": tr("test t apparié (variables, second_variables)"),
    "anova_oneway": tr("ANOVA à un facteur (variables, factor)"),
    "correlation": tr("corrélations de Pearson (variables)"),
    "regression": tr("régression linéaire (dependent, variables)"),
}


def server_instructions():
    return tr("Outils d'accès au projet OgmaLab ouvert sur l'ordinateur de l'utilisateur (analyse qualitative et "
              "statistique). Commencez par ogmalab_project_overview. Les données peuvent concerner des participants "
              "de recherche : citez les extraits avec retenue, n'essayez pas d'identifier des personnes, et "
              "rapportez les statistiques telles que calculées par OgmaLab. Les suggestions de codage doivent être "
              "validées par l'utilisateur dans OgmaLab.")


class ToolError(Exception):
    """Erreur renvoyée à l'assistant (paramètre invalide, permission absente, élément introuvable)."""


def _s(props, required=()):
    return {"type": "object", "properties": props, "required": list(required), "additionalProperties": False}


def tool_definitions():
    """[(nom, catégorie, description, schéma JSON des paramètres)] dans la langue de l'interface."""
    integer, string, number = {"type": "integer"}, {"type": "string"}, {"type": "number"}
    strings = {"type": "array", "items": {"type": "string"}}
    return [
        ("ogmalab_project_overview", PERM_STRUCTURE,
         tr("Vue d'ensemble du projet OgmaLab ouvert : nombre de documents, de thèmes, d'extraits codés, de jeux de "
            "données et de références, et les catégories d'accès autorisées par l'utilisateur."), _s({})),
        ("ogmalab_list_documents", PERM_STRUCTURE,
         tr("Liste des documents partagés : identifiant, nom, type (texte, audio, vidéo), longueur et nombre de "
            "codages."), _s({})),
        ("ogmalab_list_themes", PERM_STRUCTURE,
         tr("Arbre des thèmes (codes) avec, pour chacun, le nombre d'extraits texte, d'annotations média et de "
            "documents. Les sous-thèmes s'écrivent Parent/Enfant."), _s({})),
        ("ogmalab_read_document", PERM_TEXT,
         tr("Texte d'un document (par tranches). Utilisez offset pour lire la suite."),
         _s({"doc_id": integer, "offset": integer, "max_chars": integer}, ["doc_id"])),
        ("ogmalab_search_text", PERM_TEXT,
         tr("Recherche un mot ou une expression dans les textes partagés et renvoie chaque occurrence avec son "
            "contexte."), _s({"query": string, "max_results": integer}, ["query"])),
        ("ogmalab_get_theme_excerpts", PERM_TEXT,
         tr("Extraits codés sous un thème (et ses sous-thèmes), avec le document d'origine, et les notes des "
            "annotations audio/vidéo."), _s({"theme": string, "max_items": integer}, ["theme"])),
        ("ogmalab_list_datasets", PERM_STATS,
         tr("Liste des jeux de données quantitatives : identifiant, nom, nombre d'observations et de variables."),
         _s({})),
        ("ogmalab_describe_dataset", PERM_STATS,
         tr("Variables d'un jeu de données : nom, étiquette, type, niveau de mesure, étiquettes de valeurs, nombre de "
            "valeurs valides. Ne renvoie aucune donnée individuelle."), _s({"dataset_id": integer}, ["dataset_id"])),
        ("ogmalab_run_statistic", PERM_STATS,
         trf("Calcule une analyse avec le moteur statistique d'OgmaLab et renvoie les tableaux et l'interprétation "
             "rédigée par OgmaLab. Analyses : {0}. Les noms de variables sont ceux de ogmalab_describe_dataset. "
             "Rapportez les résultats tels quels, sans inventer de valeurs.",
             "; ".join(f"{k} = {v}" for k, v in ANALYSES.items())),
         _s({"dataset_id": integer, "analysis": {"type": "string", "enum": list(ANALYSES)}, "variables": strings,
             "second_variables": strings, "group": string, "group_values": {"type": "array", "items": string},
             "factor": string, "row": string, "column": string, "dependent": string, "test_value": number},
            ["dataset_id", "analysis"])),
        ("ogmalab_search_bibliography", PERM_BIB,
         tr("Cherche dans la bibliographie du projet (titre, auteurs, revue, année, DOI). Sans mots, renvoie toute "
            "la bibliographie."), _s({"query": string, "max_results": integer})),
        ("ogmalab_suggest_code", PERM_SUGGEST,
         tr("Propose de coder un extrait d'un document sous un thème. Rien n'est écrit : la suggestion apparaît dans "
            "OgmaLab, où l'utilisateur l'accepte ou la refuse. L'extrait doit être copié mot pour mot du document."),
         _s({"doc_id": integer, "theme": string, "excerpt": string, "rationale": string},
            ["doc_id", "theme", "excerpt"])),
    ]


def allowed_tools(perms):
    return [t for t in tool_definitions() if perms.get(t[1])]


def mcp_tool_list(perms):
    return [{"name": n, "description": d, "inputSchema": schema} for n, _c, d, schema in allowed_tools(perms)]


# ====================================================================== exécution
def _int(args, key, default=None, lo=None, hi=None):
    v = args.get(key, default)
    if v is None:
        raise ToolError(trf("Paramètre manquant : {0}", key))
    try:
        v = int(v)
    except (TypeError, ValueError) as exc:
        raise ToolError(trf("« {0} » doit être un nombre entier.", key)) from exc
    if lo is not None:
        v = max(v, lo)
    if hi is not None:
        v = min(v, hi)
    return v


def _clip(text):
    if len(text) > MAX_OUTPUT:
        return text[:MAX_OUTPUT] + "\n\n" + tr("[… réponse tronquée]")
    return text


class ToolRunner:
    """Exécute un outil pour un projet, en respectant les permissions et les documents exclus."""

    def __init__(self, db, perms, excluded_docs=()):
        self.db, self.perms, self.excluded = db, perms, set(int(x) for x in excluded_docs)
        self.suggestion = None        # rempli par ogmalab_suggest_code, transmis à l'interface

    def run(self, name, args):
        tools = {t[0]: t for t in tool_definitions()}
        if name not in tools:
            raise ToolError(trf("Outil inconnu : {0}", name))
        if not self.perms.get(tools[name][1]):
            raise ToolError(trf("L'utilisateur n'a pas autorisé cette catégorie d'accès dans OgmaLab : {0}",
                                PERMISSIONS[tools[name][1]]))
        return _clip(getattr(self, "_" + name[len("ogmalab_"):])(args or {}))

    # ---------------------------------------------------------------- structure
    def _docs(self):
        return [d for d in self.db.get_documents() if d["id"] not in self.excluded]

    def _doc(self, doc_id):
        d = self.db.get_document(doc_id)
        if d is None or doc_id in self.excluded:
            raise ToolError(trf("Document {0} introuvable ou non partagé.", doc_id))
        return d

    def _project_overview(self, args):
        docs = self._docs()
        counts = self.db.document_code_counts()
        themes = self.db.theme_code_counts()
        out = {"project": self.db.path.replace("\\", "/").split("/")[-1],
               "documents": len(docs),
               "documents_not_shared": len(self.excluded),
               "documents_by_kind": {k: sum(1 for d in docs if d["kind"] == k) for k in {d["kind"] for d in docs}},
               "themes": len(themes),
               "coded_text_excerpts": sum(counts.get(d["id"], [0, 0])[0] for d in docs),
               "media_annotations": sum(counts.get(d["id"], [0, 0])[1] for d in docs),
               "allowed_access": [k for k, v in self.perms.items() if v]}
        if self.perms.get(PERM_STATS):
            out["datasets"] = len(self.db.get_quant_datasets())
        if self.perms.get(PERM_BIB):
            out["references"] = len(self.db.get_bibliography())
        return json.dumps(out, ensure_ascii=False, indent=1)

    def _list_documents(self, args):
        counts = self.db.document_code_counts()
        rows = [{"doc_id": d["id"], "name": d["name"], "kind": d["kind"],
                 "characters": len(d["content"] or "") if d["kind"] == "text" else None,
                 "coded_excerpts": counts.get(d["id"], [0, 0])[0],
                 "media_annotations": counts.get(d["id"], [0, 0])[1]} for d in self._docs()]
        return json.dumps(rows, ensure_ascii=False, indent=1)

    def _list_themes(self, args):
        if not self.excluded:
            rows = [{k: r[k] for k in ("path", "n_text", "n_media", "n_docs")} for r in self.db.theme_code_counts()]
        else:
            rows = []
            for r in self.db.theme_code_counts():
                ex = self.db.get_theme_excerpts(r["path"])
                own_t = [x for x in ex["text"] if x["name"] == r["path"] and x["doc_id"] not in self.excluded]
                own_m = [x for x in ex["media"] if x["name"] == r["path"] and x["doc_id"] not in self.excluded]
                rows.append({"path": r["path"], "n_text": len(own_t), "n_media": len(own_m),
                             "n_docs": len({x["doc_id"] for x in own_t + own_m})})
        return json.dumps(rows, ensure_ascii=False, indent=1)

    # ---------------------------------------------------------------- textes
    def _read_document(self, args):
        d = self._doc(_int(args, "doc_id"))
        if d["kind"] != "text":
            raise ToolError(tr("Ce document est un média : lisez son verbatim (document texte) ou ses annotations."))
        text = d["content"] or ""
        off = _int(args, "offset", 0, lo=0)
        size = _int(args, "max_chars", 20000, lo=500, hi=50000)
        part = text[off:off + size]
        more = off + size < len(text)
        head = trf("Document {0} « {1} » : caractères {2} à {3} sur {4}.", d["id"], d["name"], off,
                   off + len(part), len(text))
        if more:
            head += " " + trf("Suite : offset = {0}.", off + size)
        return head + "\n\n" + part

    def _search_text(self, args):
        query = str(args.get("query") or "").strip()
        if len(query) < 2:
            raise ToolError(tr("Indiquez au moins deux caractères à chercher."))
        limit = _int(args, "max_results", 30, lo=1, hi=200)
        pat = re.compile(re.escape(query), re.I)
        hits, total = [], 0
        for d in self._docs():
            if d["kind"] != "text":
                continue
            for m in pat.finditer(d["content"] or ""):
                total += 1
                if len(hits) < limit:
                    a, b = max(m.start() - 150, 0), min(m.end() + 150, len(d["content"]))
                    hits.append({"doc_id": d["id"], "document": d["name"], "offset": m.start(),
                                 "context": " ".join(d["content"][a:b].split())})
        return json.dumps({"query": query, "total_matches": total, "shown": len(hits), "matches": hits},
                          ensure_ascii=False, indent=1)

    def _get_theme_excerpts(self, args):
        theme = str(args.get("theme") or "").strip().strip("/")
        if not theme:
            raise ToolError(trf("Paramètre manquant : {0}", "theme"))
        limit = _int(args, "max_items", 100, lo=1, hi=500)
        ex = self.db.get_theme_excerpts(theme)
        text = [x for x in ex["text"] if x["doc_id"] not in self.excluded]
        media = [x for x in ex["media"] if x["doc_id"] not in self.excluded]
        if not text and not media:
            names = [r["path"] for r in self.db.theme_code_counts()]
            close = [n for n in names if theme.lower() in n.lower()][:10]
            raise ToolError(trf("Aucun extrait pour le thème « {0} ». Thèmes proches : {1}", theme,
                                ", ".join(close) or tr("aucun")))
        out = {"theme": theme, "text_excerpts_total": len(text), "media_annotations_total": len(media),
               "text_excerpts": [{"doc_id": x["doc_id"], "document": x["doc_name"], "theme": x["name"],
                                  "excerpt": x["segment"]} for x in text[:limit]],
               "media_annotations": [{"doc_id": x["doc_id"], "document": x["doc_name"], "theme": x["name"],
                                      "start_s": round(x["timestamp"] / 1000, 1),
                                      "end_s": round(x["end_ms"] / 1000, 1) if x["end_ms"] else None,
                                      "note": x["note"]} for x in media[:limit]]}
        return json.dumps(out, ensure_ascii=False, indent=1)

    # ---------------------------------------------------------------- statistiques
    def _dataset(self, ds_id):
        row = self.db.get_quant_dataset(ds_id)
        if row is None:
            raise ToolError(trf("Jeu de données {0} introuvable.", ds_id))
        return qd.Dataset.from_json(row["data_json"], row["variables_json"], row["settings_json"], row["name"],
                                    row["id"])

    def _list_datasets(self, args):
        out = []
        for r in self.db.get_quant_datasets():
            ds = self._dataset(r["id"])
            out.append({"dataset_id": r["id"], "name": r["name"], "observations": ds.n_rows,
                        "variables": len(ds.variables), "filter_active": bool(ds.settings.get("filter"))})
        return json.dumps(out, ensure_ascii=False, indent=1)

    def _describe_dataset(self, args):
        ds = self._dataset(_int(args, "dataset_id"))
        frame = ds.clean_frame()
        out = []
        for v in ds.variables:
            col = frame[v["name"]]
            valid = col.dropna()
            if v["type"] != "numeric":
                valid = valid[valid.astype(str).str.strip() != ""]
            out.append({"name": v["name"], "label": v["label"], "type": v["type"], "measure": v["measure"],
                        "value_labels": v["values"], "valid_n": int(len(valid)),
                        "distinct_values": int(valid.nunique())})
        return json.dumps({"dataset_id": ds.id, "name": ds.name, "observations_after_filter": int(len(frame)),
                           "variables": out}, ensure_ascii=False, indent=1)

    def _check_vars(self, ds, names, frame, categorical=False):
        for n in names:
            try:
                ds.var(n)
            except KeyError as exc:
                raise ToolError(trf("Variable inconnue : {0}. Variables : {1}", n, ", ".join(ds.names()))) from exc
            if categorical and frame[n].dropna().nunique() > MAX_DISTINCT:
                raise ToolError(trf("« {0} » a plus de {1} valeurs différentes (identifiant possible) : tableau "
                                    "refusé pour protéger les participants.", n, MAX_DISTINCT))

    def _run_statistic(self, args):
        ds = self._dataset(_int(args, "dataset_id"))
        frame = ds.clean_frame()
        analysis = str(args.get("analysis") or "")
        variables = [str(v) for v in args.get("variables") or []]
        second = [str(v) for v in args.get("second_variables") or []]
        try:
            if analysis == "descriptives":
                self._check_vars(ds, variables, frame)
                res = qs.descriptives(ds, frame, variables)
            elif analysis == "frequencies":
                self._check_vars(ds, variables, frame, categorical=True)
                res = qs.frequencies(ds, frame, variables)
            elif analysis == "crosstabs":
                row, col = str(args.get("row") or ""), str(args.get("column") or "")
                self._check_vars(ds, [row, col], frame, categorical=True)
                res = qs.crosstabs(ds, frame, row, col)
            elif analysis == "ttest_one":
                self._check_vars(ds, variables, frame)
                res = qs.ttest_one(ds, frame, variables, float(args.get("test_value") or 0))
            elif analysis == "ttest_independent":
                group = str(args.get("group") or "")
                values = list(args.get("group_values") or [])
                if len(values) != 2:
                    raise ToolError(tr("group_values doit contenir exactement deux valeurs (ou étiquettes)."))
                self._check_vars(ds, variables + [group], frame)
                res = qs.ttest_independent(ds, frame, variables, group, str(values[0]), str(values[1]))
            elif analysis == "ttest_paired":
                self._check_vars(ds, variables + second, frame)
                res = qs.ttest_paired(ds, frame, variables, second)
            elif analysis == "anova_oneway":
                factor = str(args.get("factor") or "")
                self._check_vars(ds, variables + [factor], frame, categorical=False)
                res = qs.oneway_anova(ds, frame, variables, factor)
            elif analysis == "correlation":
                self._check_vars(ds, variables, frame)
                res = qs.correlations(ds, frame, variables)
            elif analysis == "regression":
                dep = str(args.get("dependent") or "")
                self._check_vars(ds, [dep] + variables, frame)
                res = qs.linear_regression(ds, frame, dep, variables, plots=(), save=())
            else:
                raise ToolError(trf("Analyse inconnue : {0}. Choix : {1}", analysis, ", ".join(ANALYSES)))
        except qs.AnalysisError as exc:
            raise ToolError(str(exc)) from exc
        return result_to_markdown(res, ds)

    # ---------------------------------------------------------------- bibliographie
    def _search_bibliography(self, args):
        limit = _int(args, "max_results", 50, lo=1, hi=500)
        rows = self.db.search_bibliography(str(args.get("query") or ""), limit)
        return json.dumps([{"key": r["citation_key"], "authors": r["authors"], "year": r["year"],
                            "title": r["title"], "journal": r["journal"], "doi": r["doi"], "url": r["url"],
                            "apa": html.unescape(re.sub(r"</?i>", "*", format_citation(r, "APA 7e")))} for r in rows],
                          ensure_ascii=False, indent=1)

    # ---------------------------------------------------------------- suggestions
    def _suggest_code(self, args):
        d = self._doc(_int(args, "doc_id"))
        theme = re.sub(r"\s*/\s*", "/", str(args.get("theme") or "").strip()).strip("/")
        excerpt = str(args.get("excerpt") or "").strip()
        if not theme or not excerpt:
            raise ToolError(tr("Indiquez un thème et un extrait."))
        if d["kind"] != "text":
            raise ToolError(tr("Les suggestions portent sur des documents texte."))
        start, end, n = anchor_segment(d["content"] or "", excerpt)
        if start is None:
            raise ToolError(tr("Extrait introuvable dans le document : copiez-le mot pour mot "
                               "(ogmalab_read_document)."))
        self.suggestion = {"doc_id": d["id"], "doc_name": d["name"], "theme": theme, "excerpt": excerpt,
                           "rationale": str(args.get("rationale") or "").strip()[:2000], "start": start, "end": end}
        msg = trf("Suggestion transmise à OgmaLab : « {0} » → {1}. Elle sera appliquée seulement si l'utilisateur "
                  "l'accepte.", excerpt[:80], theme)
        if n > 1:
            msg += " " + trf("(l'extrait apparaît {0} fois ; la première occurrence est retenue)", n)
        return msg


def _md_table(item):
    cols = [str(c).replace("|", "/") for c in item["columns"]]
    lines = []
    if item.get("title"):
        lines.append(f"**{item['title']}**")
    lines.append("| " + " | ".join(cols) + " |")
    lines.append("|" + "---|" * len(cols))
    for r in item["rows"]:
        lines.append("| " + " | ".join(str(c).replace("|", "/").replace("\n", " ") for c in r) + " |")
    for n in item.get("notes") or []:
        lines.append(f"_{n}_")
    return "\n".join(lines)


def result_to_markdown(result, ds=None):
    """Résultat OgmaLab (titres, tableaux, interprétation) en texte Markdown ; les graphiques sont omis."""
    parts = [f"## {result.title}"]
    interp = []
    for it in result.items:
        kind = it["kind"]
        if kind == "heading":
            parts.append("#" * min(it.get("level", 3) + 1, 6) + " " + it["text"])
        elif kind == "text":
            parts.append(it["text"])
        elif kind == "table":
            parts.append(_md_table(it))
        elif kind == "interp":
            interp.append((it.get("role", "main"), it["text"]))
    if interp:
        labels = {"main": tr("Interprétation"), "detail": tr("Détail"), "warn": tr("Vigilance"),
                  "learn": tr("À savoir"), "apa": tr("Rapport (APA)")}
        parts.append("### " + tr("Interprétation rédigée par OgmaLab"))
        parts += [f"- **{labels.get(role, role)}** : {text}" for role, text in interp]
    if ds is not None and ds.settings.get("filter"):
        parts.append("_" + tr("Un filtre de cas est actif dans ce jeu de données : seules les observations "
                              "sélectionnées sont analysées.") + "_")
    return "\n\n".join(parts)
