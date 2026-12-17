---
id: C8-khi-carre
parcours: C
ordre: 8
titre: Tableaux croisés et khi-carré
durée: 15 min
---

## Quand les deux variables sont catégorielles

Pour savoir si deux variables **nominales** (ou ordinales à peu de modalités) sont associées, on construit un **tableau croisé** puis on applique le **khi-carré d'indépendance**. Le test compare les effectifs **observés** à ceux qu'on attendrait si les variables étaient **indépendantes**.

- **V de Cramer** mesure la force de l'association (0 = aucune, 1 = parfaite).
- Les **résidus ajustés** indiquent quelles cellules s'écartent de l'indépendance (au-delà de ±1,96).

:::débutant
Comparez toujours des **pourcentages**, pas des effectifs bruts : 20 personnes sur 40 (50 %) et 20 sur 100 (20 %) ne racontent pas la même chose.
:::

## Conditions

- Chaque personne n'apparaît que dans **une seule** cellule.
- Au moins 80 % des cellules ont un effectif **théorique** ≥ 5, et aucune < 1. Sinon : test exact de **Fisher** (tableau 2 × 2) ou regroupement de modalités.

:::avancé
Le khi-carré dit qu'il existe une association, pas sa forme : lisez les résidus ajustés et les pourcentages. Pour deux variables ordinales, ajoutez les mesures ordinales (gamma, tau-b) qui tiennent compte de l'ordre. Pour des mesures répétées dichotomiques, utilisez McNemar ou le Q de Cochran.
:::

## Étape : Croiser programme et cycle d'études
cible: quant_menus
vérifier: resultat "Tableaux croisés" groupe cycle

Menu **Analyse › Statistiques descriptives › Tableaux croisés…**

- Ligne : **groupe** ; Colonne : **cycle**
- Cellules : **Effectifs observés**, **% en ligne** et **Résidus ajustés**
- Cochez **Khi-carré** et **Phi, V de Cramer**.

(Si vous n'avez pas suivi la leçon « Nettoyer les données », « master » apparaîtra comme une colonne à part : corrigez-le d'abord.)

## Étape : Vérifier les conditions
cible: quant_resultats
vérifier: interpretation_ouverte

Sous le tableau « Tests du khi-carré », la note indique le pourcentage de cellules avec un effectif théorique < 5. Ouvrez **« 🔎 Interpréter ce résultat »** : l'interprétation signale si le test est fiable et lit le V de Cramer.

## Étape : Un khi-carré d'ajustement
cible: quant_menus
vérifier: resultat "Test du khi-carré (ajustement)" groupe

Les trois programmes ont-ils attiré autant de participant·es ? Menu **Analyse › Tests non paramétriques › Khi-carré (ajustement)…** avec **groupe**, valeurs attendues vides (répartition égale).

## Interpréter

Gabarit APA (avec **vos** valeurs) :

> L'association entre le programme suivi et le cycle d'études n'était pas significative / était significative, χ²(ddl, *N* = …) = …, *p* = …, *V* = … .

Une association non significative ne prouve pas l'indépendance ; avec peu d'observations par cellule, la puissance est faible.

## Quiz

### Le khi-carré d'indépendance compare…
- [ ] deux moyennes
- [x] des effectifs observés à des effectifs attendus sous l'indépendance
- [ ] deux variances
> Il porte sur des fréquences, pas sur des moyennes.

### 40 % des cellules ont un effectif théorique < 5 dans un tableau 2 × 2. Que faire ?
- [ ] Ignorer la note
- [x] Rapporter le test exact de Fisher
- [ ] Faire un test t
> Fisher reste valide avec de petits effectifs.

### V de Cramer = 0,05. L'association est…
- [x] négligeable
- [ ] forte
- [ ] impossible à interpréter
> Même si p < 0,05 avec un grand échantillon, la force de l'association reste très faible.
