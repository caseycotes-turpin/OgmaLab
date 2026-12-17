---
id: C5-choisir-un-test
parcours: C
ordre: 5
titre: Choisir le bon test
durée: 15 min
---

## Quatre questions pour choisir

1. **Que cherche-t-on ?** Décrire, comparer des groupes, relier deux variables, prédire.
2. **Quel est le niveau de mesure** de la variable étudiée (dépendante) ? Nominale, ordinale ou échelle.
3. **Combien de groupes** ou de mesures ? Deux, ou trois et plus.
4. **Les groupes sont-ils indépendants** (personnes différentes) ou **appariés** (mêmes personnes mesurées plusieurs fois) ?

Puis on vérifie les **conditions d'application** (normalité, homogénéité des variances, effectifs suffisants).

## Le tableau de décision

| Objectif | Variable étudiée | Groupes | Test paramétrique | Alternative non paramétrique |
|---|---|---|---|---|
| Comparer | Échelle | 2 indépendants | Test t indépendant | Mann-Whitney |
| Comparer | Échelle | 2 appariés | Test t apparié | Wilcoxon |
| Comparer | Échelle | 3+ indépendants | ANOVA à 1 facteur | Kruskal-Wallis |
| Comparer | Échelle | 3+ appariés | ANOVA à mesures répétées (à venir) | Friedman |
| Comparer | Ordinale | 2 ou 3+ | — | Mann-Whitney, Kruskal-Wallis, Wilcoxon, Friedman |
| Associer | Nominale × nominale | — | — | Khi-carré (Fisher si petits effectifs) |
| Relier | Échelle × échelle | — | Pearson | Spearman, Kendall |
| Prédire | Échelle | — | Régression linéaire | — |

:::débutant
Les tests **non paramétriques** travaillent sur les rangs plutôt que sur les valeurs. Ils demandent moins de conditions, mais ils sont un peu moins puissants quand les conditions des tests paramétriques sont remplies.
:::

:::avancé
Le choix du test se fait **avant** de voir les résultats, à partir de la question et du plan d'étude. Changer de test parce que le premier n'est pas significatif est une forme de p-hacking. Si les conditions sont douteuses, annoncez à l'avance un test robuste (Welch, tests non paramétriques ou bootstrap).
:::

## Étape : Utiliser l'assistant
cible: apprentissage

Cliquez sur **« 🧭 Quel test ? »** en haut du panneau. Question : *les étudiant·es des trois programmes ont-ils un niveau de satisfaction différent ?* (satisfaction : échelle de 1 à 5, **ordinale**). Répondez aux questions : l'assistant doit recommander **Kruskal-Wallis**.

## Étape : Lire la fiche « Quand utiliser ce test ? »
cible: quant_menus
vérifier: aide_ouverte

Ouvrez **Analyse › Tests non paramétriques › K échantillons indépendants (Kruskal-Wallis)…** puis cliquez sur **« ❓ Quand utiliser ce test ? »** en bas de la boîte. La fiche résume le but, les conditions, les alternatives et un modèle de rapport APA.

Chaque boîte d'analyse a sa fiche.

## Étape : Lancer le test choisi
cible: quant_menus
vérifier: resultat "Test H de Kruskal-Wallis" satisfaction

Dans la même boîte : **satisfaction** dans « Variables à tester », **groupe** dans « Critère de regroupement », gardez Dunn coché, puis **OK**. Lisez ensuite l'interprétation automatique.

## Quiz

### Comparer le stress (échelle) entre hommes et femmes, distributions normales : quel test ?
- [x] Test t pour échantillons indépendants
- [ ] Test t apparié
- [ ] Khi-carré
> Deux groupes indépendants, variable d'échelle, conditions remplies.

### Comparer le sommeil des mêmes personnes avant et après le programme, différences très asymétriques et n = 20 : quel test ?
- [ ] ANOVA
- [x] Wilcoxon
- [ ] Mann-Whitney
> Mesures appariées et conditions du test t douteuses.

### Le programme suivi est-il associé au cycle d'études (deux variables nominales) ?
- [ ] Pearson
- [x] Khi-carré d'indépendance
- [ ] Régression linéaire
> Deux variables nominales : tableau croisé et khi-carré.

### Le sommeil prédit-il le stress, en tenant compte du stress initial ?
- [ ] Corrélation de Spearman
- [ ] Kruskal-Wallis
- [x] Régression linéaire multiple
> Prédire une variable d'échelle à partir de plusieurs prédicteurs.
