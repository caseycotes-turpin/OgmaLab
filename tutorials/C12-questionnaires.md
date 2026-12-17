---
id: C12-questionnaires
parcours: C
ordre: 12
titre: Questionnaires – fiabilité et analyse factorielle
durée: 25 min
---

## Un score n'est valable que si ses items vont ensemble

L'enquête contient huit items de **stress perçu** (pss1 à pss8), notés de 1 (jamais) à 5 (très souvent). Avant d'en faire un score total, deux questions se posent :

- **Fiabilité** : les items mesurent-ils la même chose ? On la résume par l'**α de Cronbach** (et l'**ω de McDonald**).
- **Structure** : combien de dimensions le questionnaire mesure-t-il, et quels items vont ensemble ? C'est le rôle de l'**analyse factorielle**.

:::débutant
Un item **inversé** est formulé dans l'autre sens : « J'ai eu le sentiment de maîtriser la situation » (pss7) exprime l'inverse du stress. Il faut le recoder (1 devient 5, 2 devient 4…) avant de l'additionner aux autres, sinon il fait baisser α.
:::

:::avancé
α suppose des items de même poids (tau-équivalence) ; ω ne le suppose pas et est souvent préféré. Pour le nombre de facteurs, l'analyse parallèle de Horn est plus fiable que le critère de Kaiser (valeurs propres > 1). En sciences humaines, les dimensions sont presque toujours corrélées : préférez une rotation oblique (Oblimin, Promax) et lisez la matrice des types.
:::

## Étape : Repérer l'item inversé
cible: quant_menus
vérifier: resultat "Analyse de fiabilité" pss7

Menu **Analyse › Échelles › Analyse de fiabilité…** : placez **pss1** à **pss8** dans « Éléments », gardez les options, puis **OK**.

Repérez l'item dont la **corrélation élément-total** est négative et regardez « α si l'élément est supprimé ».

## Étape : Recoder l'item
cible: quant_menus
vérifier: variable_existe pss7r

Menu **Transformer › Recoder…**

- Variable source : **pss7** ; variable cible : **pss7r** ; libellé : « PSS7 inversé »
- Règles : `1 = 5`, `2 = 4`, `3 = 3`, `4 = 2`, `5 = 1` (une par ligne), puis **OK**.

## Étape : Recalculer la fiabilité
cible: quant_menus
vérifier: resultat "Analyse de fiabilité" pss7r

Relancez **l'analyse de fiabilité** avec **pss1** à **pss6**, **pss7r** et **pss8**. Comment α a-t-il évolué ?

## Étape : L'analyse factorielle
cible: quant_menus
vérifier: resultat "Analyse factorielle" pss1

Menu **Analyse › Réduction des dimensions › Analyse factorielle (ACP, AFE)…**

- Variables : les huit items d'origine (**pss1** à **pss8**)
- Rotation : **Oblimin directe** ; gardez KMO, le graphique des valeurs propres et l'**analyse parallèle**, puis **OK**.

## Étape : Nommer les facteurs
cible: quant_resultats
vérifier: interpretation_ouverte

Cliquez sur **« 🔎 Interpréter ce résultat »** sous l'analyse factorielle. Lisez la **matrice des types** : quels items saturent sur chaque facteur ? Que partagent-ils ?

## Interpréter

Avant inversion, α n'est que de ,64 : l'item 7 tire l'échelle vers le bas. Une fois recodé, α dépasse ,80. L'analyse factorielle retient **deux dimensions** liées : le **débordement** (items 1 à 4) et la **perte de contrôle** (items 5 à 8, l'item 7 saturant négativement puisqu'il n'est pas inversé). Vous pouvez donc rapporter un score global fiable, et aussi deux sous-scores (calculez la fiabilité de chacun).

Gabarit APA (avec **vos** valeurs) :

> Après inversion de l'item 7, la cohérence interne de l'échelle était bonne (α = …, ω = …). Une analyse en composantes principales avec rotation oblimin (KMO = … ; Bartlett χ²(…) = …, *p* …) a retenu deux composantes expliquant … % de la variance.

## Quiz

### Un item a une corrélation élément-total négative. Le plus probable ?
- [ ] l'échelle est excellente
- [x] l'item est formulé à l'envers et doit être recodé
- [ ] il faut supprimer tous les autres items
> Recodez-le, puis recalculez α.

### Quel critère est le plus fiable pour choisir le nombre de facteurs ?
- [ ] toujours garder deux facteurs
- [ ] les valeurs propres supérieures à 1 uniquement
- [x] l'analyse parallèle, complétée par le sens théorique
> Le critère de Kaiser surestime souvent le nombre de facteurs.

### Pourquoi choisir une rotation oblique (Oblimin) ?
- [x] parce que les dimensions psychologiques sont souvent corrélées entre elles
- [ ] parce qu'elle augmente α
- [ ] parce qu'elle supprime les items faibles
> Varimax impose des facteurs indépendants, rarement réaliste en sciences humaines.
