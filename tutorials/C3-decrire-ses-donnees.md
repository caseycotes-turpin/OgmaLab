---
id: C3-decrire-ses-donnees
parcours: C
ordre: 3
titre: Décrire ses données
durée: 15 min
---

## Statistiques descriptives

Avant tout test, on **décrit** les données. Trois questions :

- **Où se situe le centre ?** moyenne (échelle), médiane (ordinal ou distribution asymétrique), mode (nominal).
- **Quelle est la dispersion ?** écart type, étendue, intervalle interquartile.
- **Quelle est la forme ?** asymétrie, aplatissement, valeurs extrêmes, normalité.

:::débutant
L'**écart type** indique de combien, en moyenne, les valeurs s'éloignent de la moyenne. Moyenne 50 et écart type 2 : presque tout le monde est entre 46 et 54. Écart type 20 : les réponses sont très dispersées.
:::

:::avancé
Les tests de normalité (Shapiro-Wilk, Kolmogorov-Smirnov avec correction de Lilliefors) sont très sensibles à la taille d'échantillon : avec n grand, ils deviennent significatifs pour des écarts négligeables. Appuyez-vous aussi sur le graphique Q-Q et les indices d'asymétrie (|asymétrie / erreur std.| > 2 à 3).
:::

## Étape : Fréquences des variables catégorielles
cible: quant_menus
vérifier: resultat "Fréquences" groupe

Menu **Analyse › Statistiques descriptives › Fréquences…** : placez **groupe** (Programme suivi) et **soutien** dans « Variables », choisissez le graphique « Barres », puis **OK**.

Le résultat s'affiche dans **📊 Résultats**.

## Étape : Explorer le stress selon le programme
cible: quant_menus
vérifier: resultat "Explorer" stress_post

Menu **Analyse › Statistiques descriptives › Explorer…** :

- Variables dépendantes : **stress_post**
- Facteur : **groupe**
- Gardez les graphiques et les tests de normalité cochés.

Observez la moyenne, la médiane, l'écart type et les tests de normalité de chaque groupe.

## Étape : Un histogramme
cible: quant_menus
vérifier: resultat "Graphique"

Menu **Graphiques › Générateur de graphiques…** : type **Histogramme**, variable **sommeil** dans « Axe X ». Gardez la courbe normale.

## Interpréter

Dans un article (style APA), on rapporte les descriptives ainsi :

> Dans le groupe contrôle, le stress après le programme était en moyenne de *M* = … (*ÉT* = …).

(Complétez avec **vos** valeurs, lues dans les résultats, arrondies à deux décimales.) Un tableau descriptif par groupe est souvent plus lisible qu'une liste de chiffres dans le texte.

Cliquez sur **« 🎓 Expliquer avec le tuteur »** dans l'onglet Résultats pour faire commenter un résultat précis.

## Quiz

### Pour une variable très asymétrique (ex. revenus), quel indicateur de tendance centrale est le plus représentatif ?
- [ ] La moyenne
- [x] La médiane
- [ ] Le mode
> La médiane est peu sensible aux valeurs extrêmes.

### Que mesure l'écart type ?
- [ ] La valeur la plus fréquente
- [x] La dispersion des valeurs autour de la moyenne
- [ ] La différence entre deux groupes
> Plus l'écart type est grand, plus les valeurs sont dispersées.

### Avec 500 participant·es, un Shapiro-Wilk significatif signifie…
- [ ] que les données sont forcément inutilisables
- [x] qu'il faut regarder le graphique Q-Q : l'écart peut être négligeable
- [ ] qu'il faut supprimer des participant·es
> Avec de grands échantillons, les tests de normalité détectent des écarts minimes ; les tests t et F restent robustes.
