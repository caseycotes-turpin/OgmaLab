---
id: C6-comparer-des-groupes
parcours: C
ordre: 6
titre: Comparer des groupes : test t et ANOVA
durée: 20 min
---

## Rappel avant de comparer

Cette leçon applique la logique vue dans **« La logique des tests statistiques »** : on pose H₀ (« les groupes ont la même moyenne »), on lit la valeur *p*, puis on rapporte toujours une **taille d'effet** et, si possible, un **intervalle de confiance**.

- **Test t** : deux groupes ; **ANOVA** : trois groupes ou plus.
- Les deux supposent une variable d'échelle à peu près normale dans chaque groupe et des variances comparables (test de **Levene**).

:::débutant
*p* = 0,03 ne veut pas dire « 3 % de chances que H₀ soit vraie ». Cela veut dire : si les groupes étaient vraiment identiques, on observerait une différence aussi grande dans 3 % des échantillons seulement.
:::

:::avancé
Multiplier les tests gonfle le risque d'erreur de type I : d'où les corrections post hoc (Tukey, Bonferroni) après une ANOVA plutôt qu'une série de tests t.
:::

## Étape : Choisir le bon test
cible: apprentissage

Cliquez sur **« 🧭 Quel test ? »** en haut de ce panneau et répondez : *comparer des groupes* › *échelle* › *deux* › *indépendants*. L'assistant recommande le **test t pour échantillons indépendants**. Fermez-le ensuite.

## Étape : Test t – le stress selon le sexe
cible: quant_menus
vérifier: resultat "Test t pour échantillons indépendants" stress_post sexe

Menu **Analyse › Comparer les moyennes › Test t pour échantillons indépendants…**

- Variables à tester : **stress_post**
- Critère de regroupement : **sexe** ; Groupe 1 = `1`, Groupe 2 = `2`

Lisez d'abord le **test de Levene** : s'il est significatif (*p* < 0,05), utilisez la ligne « variances inégales » (Welch).

## Étape : ANOVA – le stress selon le programme
cible: quant_menus
vérifier: resultat "ANOVA à 1 facteur" stress_post Tukey

Menu **Analyse › Comparer les moyennes › ANOVA à 1 facteur…**

- Variables dépendantes : **stress_post** ; Facteur : **groupe**
- Cochez **Welch** et le post hoc **Tukey** (et **Games-Howell** si Levene est significatif).

## Étape : Lire l'interprétation automatique
cible: quant_resultats
vérifier: interpretation_ouverte

Dans **📊 Résultats**, cliquez sur **« 🔎 Interpréter ce résultat »** sous l'ANOVA. La lecture est produite par des règles à partir des valeurs exactes : Levene, F, η², comparaisons post hoc et une phrase APA prête à adapter.

Pour aller plus loin, cliquez sur **« 🎓 Demander au tuteur »** et posez-lui une question sur ce résultat.

## Interpréter

Lecture d'une ANOVA :

1. **Levene** : les variances sont-elles homogènes ? Sinon, lisez Welch.
2. **F et *p*** : existe-t-il au moins une différence entre les groupes ?
3. **Êta carré** : quelle part de la variance du stress est expliquée par le programme ? (≈ 0,01 petit, 0,06 moyen, 0,14 grand)
4. **Post hoc** : quels groupes diffèrent (astérisques) ?

Gabarit APA (à compléter avec **vos** valeurs) :

> Une ANOVA à un facteur montre un effet du programme sur le stress, *F*(ddl₁, ddl₂) = …, *p* = …, η² = … . Les comparaisons de Tukey indiquent que … .

:::avancé
Ce plan compare des groupes **non randomisés** si les participant·es ont choisi leur programme : une différence ne prouve pas que le programme **cause** la baisse de stress. Contrôler le stress initial (ANCOVA avec stress_pre comme covariable, phase suivante) ou analyser diff_stress serait plus juste.
:::

## Quiz

### p = 0,03 signifie…
- [ ] 3 % de chances que l'hypothèse nulle soit vraie
- [x] une différence aussi grande serait rare (3 %) si H₀ était vraie
- [ ] l'effet est grand
> La valeur p est calculée en supposant H₀ vraie ; elle ne dit rien de la taille de l'effet.

### Le test de Levene est significatif. Quelle ligne du test t lisez-vous ?
- [ ] Hypothèse de variances égales
- [x] Hypothèse de variances inégales (Welch)
- [ ] Aucune, le test est invalide
> Welch ne suppose pas l'égalité des variances.

### Pourquoi faire des tests post hoc après une ANOVA significative ?
- [x] Pour savoir quels groupes diffèrent, en contrôlant les erreurs de type I
- [ ] Pour augmenter la valeur de F
- [ ] Pour vérifier la normalité
> L'ANOVA dit qu'il existe une différence ; le post hoc dit où elle se trouve.
