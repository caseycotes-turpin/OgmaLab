---
id: C9-tests-non-parametriques
parcours: C
ordre: 9
titre: Les tests non paramétriques
durée: 20 min
---

## Quand les conditions ne sont pas remplies

Les tests **non paramétriques** ne supposent pas une distribution normale : ils travaillent sur les **rangs** des observations. On les utilise :

- pour des variables **ordinales** (échelles de Likert item par item) ;
- pour des variables d'échelle **très asymétriques** ou avec des valeurs extrêmes, surtout avec de petits échantillons.

| Situation | Paramétrique | Non paramétrique |
|---|---|---|
| 2 groupes indépendants | Test t | **Mann-Whitney** |
| 3+ groupes indépendants | ANOVA | **Kruskal-Wallis** (+ Dunn) |
| 2 mesures appariées | Test t apparié | **Wilcoxon** (ou signes) |
| 3+ mesures répétées | ANOVA à mesures répétées | **Friedman** |

:::débutant
Avec ces tests, on rapporte des **médianes** (*Mdn*) plutôt que des moyennes, et une taille d'effet adaptée : r pour Mann-Whitney et Wilcoxon, ε² pour Kruskal-Wallis, W de Kendall pour Friedman.
:::

:::avancé
Mann-Whitney compare des distributions, pas strictement des médianes : il ne teste une différence de médianes que si les deux distributions ont la même forme. Quand les conditions du test t sont remplies, les tests sur les rangs sont un peu moins puissants (efficacité relative d'environ 95 % pour Mann-Whitney face à une loi normale).
:::

## Étape : Une variable ordinale entre deux groupes
cible: quant_menus
vérifier: resultat "Test U de Mann-Whitney" satisfaction

Menu **Analyse › Tests non paramétriques › 2 échantillons indépendants (Mann-Whitney)…** : **satisfaction** dans « Variables à tester », **sexe** comme critère, Groupe 1 = `1`, Groupe 2 = `2`.

## Étape : Trois groupes avec Kruskal-Wallis
cible: quant_menus
vérifier: resultat "Test H de Kruskal-Wallis" stress_post

Menu **Analyse › Tests non paramétriques › K échantillons indépendants (Kruskal-Wallis)…** : **stress_post**, critère **groupe**, Dunn coché.

Comparez avec l'ANOVA de la leçon « Comparer des groupes » : la conclusion est-elle la même ?

## Étape : Avant / après avec Wilcoxon
cible: quant_menus
vérifier: resultat "Test des rangs signés de Wilcoxon" stress_pre

Menu **Analyse › Tests non paramétriques › 2 échantillons liés…** : **stress_pre** en Variable 1, **stress_post** en Variable 2, test **Wilcoxon**.

## Étape : Lire l'interprétation
cible: quant_resultats
vérifier: interpretation_ouverte

Ouvrez **« 🔎 Interpréter ce résultat »** sous le test de Wilcoxon : combien de personnes ont vu leur stress baisser ? Quelle est la taille d'effet r ?

## Interpréter

Quand un test paramétrique et son équivalent non paramétrique concluent de la même façon, le résultat est **robuste** aux hypothèses de distribution : on peut le signaler dans l'article. S'ils divergent, examinez les distributions (valeurs extrêmes, asymétrie) avant de choisir, et dites lequel vous avez prévu d'utiliser.

## Quiz

### Satisfaction sur une échelle de 1 à 5, deux groupes indépendants : quel test ?
- [x] Mann-Whitney
- [ ] Test t apparié
- [ ] Friedman
> Variable ordinale, groupes indépendants.

### Après un Kruskal-Wallis significatif, on fait…
- [ ] un test de Levene
- [x] des comparaisons par paires corrigées (Dunn)
- [ ] une régression
> Comme après une ANOVA, il faut localiser les différences en contrôlant l'erreur de type I.

### Que rapporte-t-on avec un test de Wilcoxon ?
- [ ] Les moyennes et le d de Cohen
- [x] Les médianes, z, p et r
- [ ] Le R²
> Médianes et taille d'effet r = |z| / √N.
