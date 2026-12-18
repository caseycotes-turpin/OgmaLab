---
id: C1-variables-et-donnees
parcours: C
ordre: 1
titre: Variables, niveaux de mesure et préparation des données
durée: 15 min
---

## Variables et niveaux de mesure

Une **variable** est une caractéristique qui varie d'une personne à l'autre. Son **niveau de mesure** détermine les analyses possibles :

| Niveau | Définition | Exemples (projet) | Statistiques adaptées |
|---|---|---|---|
| Nominal | Catégories sans ordre | sexe, programme suivi | effectifs, %, mode, khi-carré |
| Ordinal | Catégories ordonnées | soutien (1 à 5), satisfaction | médiane, rangs, Spearman |
| Échelle | Nombres avec écarts égaux | âge, stress, sommeil | moyenne, écart type, t, ANOVA, Pearson |

:::débutant
Truc : si « 2 fois plus » a un sens (8 h de sommeil = 2 × 4 h), c'est une variable à échelle. Si ce sont des catégories codées par des chiffres (1 = Homme, 2 = Femme), c'est nominal : la moyenne de « sexe » n'a aucun sens !
:::

:::avancé
Les échelles de Likert sont ordinales item par item ; un score composite (somme de plusieurs items) est souvent traité comme une échelle, à condition d'avoir vérifié sa fidélité (alpha de Cronbach, prochaine phase) et de le justifier.
:::

## Étape : L'affichage des variables
cible: quant_onglet:variables
vérifier: onglet_quant variables

Dans l'espace **📈 Quantitatif**, ouvrez le sous-onglet **🧾 Affichage des variables**. Chaque ligne décrit une variable : nom, type, libellé, **valeurs** (étiquettes), **manquant** et **mesure**.

## Étape : Ajouter une étiquette de valeur
cible: quant_variables
vérifier: etiquette satisfaction 3

La variable **satisfaction** n'a pas d'étiquette pour la valeur 3. Double-cliquez dans sa cellule **Valeurs** et ajoutez `3=Neutre` à la fin (séparé par un point-virgule), puis appuyez sur Entrée.

## Étape : Repérer les valeurs manquantes
cible: quant_onglet:données

Ouvrez **📋 Affichage des données**. Pour la variable **age**, la valeur `999` est déclarée **manquante** (colonne Manquant) : elle s'affiche en rouge et sera exclue des calculs.

:::débutant
Coder une non-réponse par 999 évite de la confondre avec une vraie valeur ; mais il faut absolument la déclarer comme manquante, sinon l'âge moyen serait faussé.
:::

Cochez **« Étiquettes de valeurs »** en haut pour voir « Méditation » au lieu de « 2 ».

## Étape : Calculer une nouvelle variable
cible: quant_menus
vérifier: variable_existe diff_stress

Créez la variation du stress : menu **Transformer › Calculer la variable…**

- Variable cible : `diff_stress`
- Expression : `stress_post - stress_pre`

Une valeur négative signifiera que le stress a **diminué**.

## Interpréter

Préparer les données représente souvent la plus grande partie du travail : vérifier les valeurs aberrantes, déclarer les manquants, étiqueter les catégories et créer les scores. Notez chaque transformation (dans un mémo) pour qu'elle soit reproductible.

## Quiz

### « Programme suivi » (contrôle, méditation, sport) est une variable…
- [x] nominale
- [ ] ordinale
- [ ] à échelle
> Les catégories n'ont pas d'ordre naturel.

### Pourquoi déclarer 999 comme valeur manquante ?
- [ ] Pour l'afficher en gras
- [x] Pour qu'elle ne soit pas incluse dans les calculs (ex. la moyenne d'âge)
- [ ] Parce que le logiciel l'interdit
> Une valeur manquante non déclarée fausse toutes les statistiques.

### Que signifie une valeur négative de diff_stress ?
- [x] Le stress a diminué après le programme
- [ ] Le stress a augmenté
- [ ] La donnée est manquante
> diff_stress = après − avant : négatif = baisse.
