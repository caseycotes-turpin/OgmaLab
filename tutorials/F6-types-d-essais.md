---
id: F6-types-d-essais
parcours: F
ordre: 6
titre: Base de connaissances : les types d'essais randomisés
durée: 20 min
---

## Comment lire cette fiche

Cette leçon est une **base de connaissances** : pas de manipulation, seulement des repères pour choisir un plan d'essai, savoir comment l'analyser dans OgmaLab et quelle extension de CONSORT suivre pour le rapporter.

Pour chaque plan : **à quoi il sert**, **quand le choisir**, **les pièges** et **l'analyse**.

:::débutant
Retenez d'abord la question à laquelle chaque plan répond. Le reste (calculs, extensions de CONSORT) sert au moment de rédiger le protocole.
:::

## Essai parallèle de supériorité

**À quoi il sert** : montrer qu'une intervention fait **mieux** qu'un contrôle (placebo, soins habituels, autre traitement). Chaque participant reçoit un seul bras ; c'est le plan de référence.

**Quand le choisir** : la question est « est-ce plus efficace ? » et le critère peut être mesuré une fois chez chacun.

**Pièges** : un résultat non significatif ne prouve pas que les bras sont équivalents ; les analyses multiples (critères secondaires, sous-groupes) gonflent le risque de faux positif.

**Analyse dans OgmaLab** : Analyse › Essais cliniques : critère continu (ANCOVA), critère binaire, survie, suivi longitudinal (leçons F3 et F4). **Rapport** : CONSORT 2025.

## Non-infériorité et équivalence

**À quoi il sert** : montrer qu'une intervention plus simple, moins chère ou mieux tolérée **n'est pas moins bonne** que la référence au-delà d'une **marge** fixée à l'avance (non-infériorité), ou qu'elle ne diffère pas dans un sens ni dans l'autre (équivalence).

**Quand le choisir** : un traitement efficace existe déjà et rendre le nouveau traitement plus « commode » justifie une petite perte possible d'efficacité.

**Pièges** : la marge doit être justifiée cliniquement **et** à partir de l'effet connu de la référence contre placebo ; une mauvaise observance rapproche les bras et favorise à tort la non-infériorité, d'où l'intérêt d'analyser à la fois en intention de traiter et per protocole.

**Analyse** : Analyse › Essais cliniques › Non-infériorité / équivalence (leçon F5). **Rapport** : extension CONSORT non-infériorité et équivalence.

## Essai croisé (cross-over)

**À quoi il sert** : chaque participant reçoit **les deux traitements** dans un ordre tiré au sort, séparés par une période de sevrage ; chacun est son propre témoin, ce qui demande beaucoup moins de participants.

**Quand le choisir** : maladie **chronique et stable**, traitement à effet **rapide et réversible** (douleur chronique, hypertension, sommeil).

**Pièges** : inadapté si la maladie guérit ou si l'effet persiste (**report**) ; les abandons en cours d'étude coûtent cher, puisque chaque personne compte double.

**Analyse** : Analyse › Essais cliniques › Essai croisé 2×2 (leçon F5). **Rapport** : extension CONSORT pour les essais croisés.

## Essai en grappes

**À quoi il sert** : on tire au sort des **groupes** (écoles, cliniques, villages) plutôt que des personnes.

**Quand le choisir** : l'intervention s'adresse au groupe (formation des soignants, programme scolaire) ou risque de **contaminer** le bras contrôle si on randomise des individus d'un même lieu.

**Pièges** : les membres d'une grappe se ressemblent (**CCI**) : il faut plus de participants (effet de plan 1 + (m − 1) × CCI) et une analyse qui tient compte des grappes. Avec peu de grappes (moins d'une quinzaine par bras), les déséquilibres sont fréquents et les erreurs types fragiles. Le recrutement après la randomisation peut introduire un biais de sélection.

**Analyse** : Analyse › Essais cliniques › Essai randomisé en grappes, ou Modèle linéaire mixte (leçon F5). **Rapport** : extension CONSORT pour les essais en grappes.

## Essai factoriel

**À quoi il sert** : tester **deux interventions (ou plus) en même temps**. En 2×2, chaque participant est randomisé pour A (oui/non) et pour B (oui/non) : quatre groupes, deux questions pour le prix d'un essai.

**Quand le choisir** : les deux interventions agissent par des mécanismes différents et on s'attend à peu d'**interaction**.

**Pièges** : s'il y a interaction (A marche moins bien avec B), les effets principaux deviennent difficiles à interpréter et la puissance pour détecter l'interaction est faible ; il faut le prévoir au protocole.

**Analyse** : Modèle linéaire général univarié avec les deux facteurs et leur interaction, ou régression logistique pour un critère binaire. **Rapport** : extension CONSORT pour les essais factoriels.

## Essai en escalier (stepped wedge)

**À quoi il sert** : toutes les grappes commencent sans l'intervention puis **basculent** vers l'intervention, une vague après l'autre, dans un ordre tiré au sort ; à la fin, toutes l'ont reçue.

**Quand le choisir** : l'intervention sera déployée partout de toute façon (politique, programme) mais ne peut pas l'être d'un coup, ou il paraît inacceptable de la refuser à certaines grappes.

**Pièges** : l'effet de l'intervention est **confondu avec le temps** (tendances saisonnières, autres changements) ; l'analyse doit modéliser la période. L'essai dure plus longtemps que l'essai en grappes classique.

**Analyse** : Modèle linéaire mixte avec la grappe en effet aléatoire, la période et l'exposition à l'intervention en effets fixes (données en format long : une ligne par mesure). **Rapport** : extension CONSORT pour les essais en escalier.

## Essai pilote et de faisabilité

**À quoi il sert** : vérifier qu'un futur essai est **réalisable** : rythme de recrutement, acceptabilité, observance, rétention, qualité des mesures, procédures de randomisation.

**Pièges** : un essai pilote n'est **pas** fait pour tester l'efficacité ; son estimation de l'effet est trop imprécise pour calculer la taille d'un essai définitif. Fixez à l'avance des **critères de progression** (par exemple « au moins 70 % de rétention »).

**Analyse** : surtout descriptive (proportions et intervalles de confiance) ; l'écart type observé peut nourrir le calcul de taille d'échantillon (Analyse › Essais cliniques › Taille d'échantillon). **Rapport** : extension CONSORT pour les essais pilotes et de faisabilité.

## Essai pragmatique ou explicatif

Ce n'est pas un plan différent mais un **continuum** : un essai **explicatif** teste si l'intervention peut marcher dans des conditions idéales (participants sélectionnés, intervention très contrôlée) ; un essai **pragmatique** teste si elle marche **en pratique courante** (critères d'inclusion larges, soignants habituels, critère important pour les patients).

L'outil **PRECIS-2** situe un essai sur neuf dimensions (éligibilité, recrutement, cadre, organisation, souplesse de l'intervention et de l'observance, suivi, critère principal, analyse). **Rapport** : extension CONSORT pour les essais pragmatiques.

## Essai N-de-1

**À quoi il sert** : un seul patient reçoit plusieurs fois, dans un ordre aléatoire, le traitement et son alternative (par exemple ABBA BAAB), pour savoir **ce qui marche pour lui**. Plusieurs essais N-de-1 peuvent ensuite être combinés.

**Quand le choisir** : mêmes conditions que l'essai croisé (maladie stable, effet rapide et réversible), décision thérapeutique individuelle.

**Analyse** : comparaison des paires de périodes chez le patient (test t apparié, Wilcoxon) ; pour plusieurs patients, modèle linéaire mixte. **Rapport** : CENT (extension CONSORT pour les essais N-de-1).

## Plans adaptatifs, plateformes et SMART

- **Plan adaptatif** : des **analyses intermédiaires** prévues au protocole permettent d'arrêter tôt (efficacité, futilité), de réajuster l'effectif ou d'abandonner un bras. Les règles doivent être fixées **avant** de voir les données, sinon le risque de faux positif augmente. **Rapport** : extension CONSORT ACE.
- **Essai plateforme** : un protocole maître où des bras entrent et sortent au fil du temps contre un contrôle commun (fréquent en oncologie et pendant la pandémie de COVID-19).
- **SMART** (randomisation séquentielle multiple) : les participants qui ne répondent pas au premier traitement sont **randomisés à nouveau** ; cela sert à construire des stratégies de traitement adaptées à la réponse.

Ces plans demandent des simulations et un statisticien dès la conception ; OgmaLab permet d'en analyser chaque étape, mais pas de planifier les règles d'arrêt.

:::avancé
Pour ces plans, les « valeurs p » des analyses intermédiaires doivent être comparées à des seuils corrigés (O'Brien-Fleming, Pocock, fonctions de dépense d'alpha) ; un seuil de 0,05 à chaque analyse donnerait un risque global d'erreur bien supérieur à 5 %.
:::

## Quiz

### Une équipe veut savoir si un programme scolaire de gestion du stress réduit l'anxiété. Le programme est donné à toute la classe. Quel plan ?
- [ ] un essai croisé
- [x] un essai en grappes, avec la classe ou l'école comme unité de randomisation
- [ ] un essai N-de-1
> Randomiser les élèves d'une même classe exposerait le bras contrôle au programme (contamination).

### Dans un essai factoriel 2×2, qu'est-ce qui menace l'interprétation des effets principaux ?
- [ ] la petite taille des quatre groupes
- [x] une interaction entre les deux interventions
- [ ] le fait que chaque participant reçoive deux traitements
> Si A n'a pas le même effet avec ou sans B, « l'effet de A » n'a plus de sens unique.

### Pourquoi l'analyse d'un essai en escalier doit-elle modéliser la période ?
- [x] parce que l'intervention est introduite au fil du temps, donc son effet est mêlé aux tendances temporelles
- [ ] parce que les grappes sont trop petites
- [ ] parce que le critère est toujours binaire
> Les périodes tardives comptent plus de grappes exposées : sans ajustement, toute tendance temporelle passerait pour un effet.

### À quoi sert un essai pilote ?
- [ ] estimer précisément l'effet du traitement
- [x] vérifier qu'un essai définitif est réalisable (recrutement, rétention, procédures)
- [ ] remplacer l'essai définitif quand l'effet est grand
> L'estimation de l'effet issue d'un pilote est trop imprécise pour conclure ou pour dimensionner l'essai.
