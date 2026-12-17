# Aide des analyses – « Quand utiliser ce test ? »

Chaque section porte exactement le titre de la boîte de dialogue correspondante. Les sous-titres « ### » sont libres.
Ce fichier peut être corrigé sans toucher au code.

## Fréquences

### À quoi sert-il ?
Compter combien de fois chaque valeur apparaît et en donner les pourcentages. C'est la première analyse à faire sur toute variable, pour repérer les erreurs de saisie, les valeurs manquantes et les catégories rares.

### Quand l'utiliser ?
- Variables **nominales** (sexe, programme) et **ordinales** (échelle de Likert).
- Pour une variable d'échelle, préférez « Descriptives » ou un histogramme ; les « Statistiques » de cette boîte restent utiles (moyenne, médiane, quartiles).

### Points de vigilance
- Lisez le **pourcentage valide** (sans les manquants) et dites combien de valeurs manquent.
- Une valeur sans étiquette ou hors de l'échelle prévue (ex. 9 sur une échelle de 1 à 5) signale souvent une erreur de saisie ou un code de non-réponse à déclarer comme manquant.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Sur 150 participant·es, 61 (40,7 %) ont suivi le programme de méditation.

## Descriptives

### À quoi sert-il ?
Résumer des variables d'échelle : N, minimum, maximum, moyenne, écart type, asymétrie et aplatissement. L'option « scores Z » standardise les variables (moyenne 0, écart type 1).

### Quand l'utiliser ?
- Variables **d'échelle** (scores, âge, durées).
- Pour décrire l'échantillon dans la section Méthode, et avant tout test paramétrique.

### Conditions d'application
- La moyenne et l'écart type supposent une distribution à peu près symétrique. Si l'asymétrie dépasse ±1, la **médiane** et l'**écart interquartile** (menu Explorer) décrivent mieux les données.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Le stress après le programme était en moyenne de *M* = 57,67 (*ÉT* = 14,65).

## Explorer

### À quoi sert-il ?
Examiner en détail la distribution d'une variable, éventuellement par groupe : médiane, intervalle de confiance de la moyenne, moyenne tronquée, valeurs extrêmes, **tests de normalité** (Shapiro-Wilk, Kolmogorov-Smirnov), boîtes à moustaches, histogrammes et Q-Q plots.

### Quand l'utiliser ?
- Avant un test t ou une ANOVA, pour vérifier la **normalité dans chaque groupe** (mettez la variable de groupe en « Facteur »).
- Pour repérer les valeurs atypiques.

### Comment lire
- Shapiro-Wilk *p* < 0,05 : écart significatif à la normale. Avec de grands échantillons (n > 100), ce test détecte des écarts minimes : regardez aussi le Q-Q plot.
- Les points isolés de la boîte à moustaches sont des valeurs atypiques : vérifiez-les, ne les supprimez pas sans raison.

### Si les conditions ne sont pas remplies
Petits échantillons non normaux : tests non paramétriques (Mann-Whitney, Kruskal-Wallis, Wilcoxon) ou transformation (logarithme, racine carrée).

### Rapporter (APA) – exemple tiré du projet d’entraînement
> La normalité des distributions a été vérifiée par le test de Shapiro-Wilk (tous les *p* > ,05).

## Tableaux croisés

### À quoi sert-il ?
Croiser deux variables catégorielles et tester leur **association** avec le khi-carré d'indépendance. Le V de Cramer mesure la force de l'association.

### Quand l'utiliser ?
- Deux variables **nominales ou ordinales** (ex. programme × cycle d'études).
- Chaque personne ne compte qu'une fois dans le tableau (observations indépendantes).

### Conditions d'application
- Effectifs **théoriques** ≥ 5 dans au moins 80 % des cellules, et aucun < 1 (voir la note sous le tableau).

### Si les conditions ne sont pas remplies
- Tableau 2 × 2 : **test exact de Fisher**.
- Sinon : regroupez des modalités rares.
- Mesures répétées sur les mêmes personnes : McNemar (2 échantillons liés) ou Q de Cochran.

### Lecture
Affichez les **% en ligne** (ou en colonne) pour comparer des groupes de tailles différentes, et les **résidus ajustés** : au-delà de ±1,96, la cellule contribue à l'association.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> L'association entre le sexe et le programme suivi n'était pas significative, χ²(2, *N* = 150) = 0,36, *p* = ,837, *V* = ,05.

## Moyennes

### À quoi sert-il ?
Afficher moyenne, effectif et écart type d'une variable d'échelle pour chaque groupe. L'option « Tableau ANOVA et êta » donne un premier test global.

### Quand l'utiliser ?
Pour un tableau descriptif rapide par groupe. Pour un vrai test avec conditions et post hoc, utilisez « ANOVA à 1 facteur » ou un test t.

## Test t pour échantillon unique

### À quoi sert-il ?
Comparer la moyenne d'un échantillon à une **valeur de référence** fixée à l'avance (norme publiée, point milieu d'une échelle, seuil clinique).

### Conditions d'application
- Variable d'échelle, observations indépendantes.
- Distribution à peu près normale (moins important au-delà de 30 observations).

### Si les conditions ne sont pas remplies
Test de Wilcoxon contre une médiane de référence, ou test binomial sur une variable dichotomisée.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Le stress moyen (*M* = 57,67, *ÉT* = 14,65) était significativement supérieur à la norme de 50, *t*(149) = 6,41, *p* < ,001, *d* = 0,52.

## Test t pour échantillons indépendants

### À quoi sert-il ?
Comparer les moyennes de **deux groupes différents** (ex. hommes et femmes) sur une variable d'échelle.

### Conditions d'application
- Variable dépendante d'échelle ; deux groupes **indépendants** (chaque personne dans un seul groupe).
- Normalité dans chaque groupe (moins critique si chaque groupe a plus de 30 personnes).
- Homogénéité des variances : vérifiée par le **test de Levene**. S'il est significatif, lisez la ligne « variances inégales » (Welch). Beaucoup d'auteurs recommandent Welch par défaut.

### Si les conditions ne sont pas remplies
Test U de **Mann-Whitney** (Analyse › Tests non paramétriques).

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Les hommes (*M* = 58,96, *ÉT* = 13,75) et les femmes (*M* = 56,39, *ÉT* = 15,48) ne différaient pas significativement, *t*(148) = 1,07, *p* = ,285, *d* = 0,18.

## Test t pour échantillons appariés

### À quoi sert-il ?
Comparer **deux mesures prises sur les mêmes personnes** : avant / après, deux conditions, deux évaluateurs.

### Conditions d'application
- Deux variables d'échelle mesurées sur les mêmes personnes (une ligne par personne).
- La **différence** entre les deux mesures doit être à peu près normale.

### Si les conditions ne sont pas remplies
Test des rangs signés de **Wilcoxon** (2 échantillons liés).

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Le stress a diminué entre le début (*M* = 62,58, *ÉT* = 11,30) et la fin du programme (*M* = 57,67, *ÉT* = 14,65), *t*(149) = 6,80, *p* < ,001, *d*z = 0,56.

## ANOVA à 1 facteur

### À quoi sert-il ?
Comparer les moyennes de **trois groupes indépendants ou plus** (ex. contrôle, méditation, sport). Avec deux groupes, elle équivaut au test t.

### Conditions d'application
- Variable dépendante d'échelle ; groupes indépendants.
- Normalité dans chaque groupe (robuste si les groupes sont assez grands et de tailles proches).
- Homogénéité des variances (**Levene**). Si elle n'est pas respectée : cochez **Welch** et le post hoc **Games-Howell**.

### Après un F significatif
L'ANOVA dit seulement qu'il existe une différence. Les **tests post hoc** disent laquelle : **Tukey** (variances égales), **Games-Howell** (variances inégales), **Bonferroni** (peu de comparaisons planifiées).

### Si les conditions ne sont pas remplies
**Kruskal-Wallis** avec comparaisons de Dunn.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Une ANOVA à un facteur a montré un effet du programme sur le stress, *F*(2, 147) = 3,17, *p* = ,045, η² = ,04. Le test de Tukey indique un stress plus faible dans le groupe méditation que dans le groupe contrôle (*p* = ,043).

## Corrélations bivariées

### À quoi sert-il ?
Mesurer l'intensité et le sens de la **relation entre deux variables** (de −1 à +1).

### Quel coefficient ?
- **Pearson** : deux variables d'échelle, relation linéaire, pas de valeurs extrêmes marquées.
- **Spearman** ou **tau-b de Kendall** : variables ordinales, relation monotone non linéaire, valeurs extrêmes ou distributions asymétriques. Kendall convient mieux aux petits échantillons avec beaucoup d'ex aequo.

### Points de vigilance
- Regardez toujours le **nuage de points** (Graphiques) : une corrélation nulle peut cacher une relation courbe.
- Corrélation n'est pas causalité.
- Beaucoup de corrélations testées = risque de faux positifs ; corrigez (Bonferroni) ou annoncez les hypothèses à l'avance.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Le sommeil était négativement corrélé au stress après le programme, *r*(148) = −,48, *p* < ,001.

## Régression linéaire

### À quoi sert-il ?
**Prédire** une variable d'échelle à partir d'un ou plusieurs prédicteurs, et estimer la contribution propre de chacun en contrôlant les autres.

### Conditions d'application
- Relation linéaire entre prédicteurs et variable dépendante.
- Résidus indépendants (Durbin-Watson entre 1,5 et 2,5), normaux (histogramme, P-P) et de variance constante (nuage ZRESID × ZPRED sans entonnoir).
- Pas de colinéarité forte (VIF < 5, tolérance > 0,2).
- Au moins 10 à 20 observations par prédicteur.

### Méthode
« Entrée » (tous les prédicteurs choisis par la théorie) est recommandée. Les méthodes pas à pas exploitent le hasard de l'échantillon : à réserver à l'exploration.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Le modèle expliquait 67 % de la variance du stress final, *F*(3, 146) = 100,53, *p* < ,001, *R*² = ,67. Le stress initial (β = ,72, *p* < ,001) et le sommeil (β = −,21, *p* < ,001) étaient des prédicteurs significatifs.

## Khi-carré (ajustement)

### À quoi sert-il ?
Tester si la répartition d'**une** variable catégorielle correspond à une répartition attendue : égale entre catégories, ou proportions connues (ex. population : 50;30;20).

### Conditions d'application
Effectifs attendus ≥ 5 dans chaque catégorie ; observations indépendantes.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> La répartition entre les trois programmes ne différait pas d'une répartition égale, χ²(2, *N* = 150) = 3,72, *p* = ,156.

## Test binomial

### À quoi sert-il ?
Tester si la proportion d'une catégorie dans une variable **dichotomique** diffère d'une proportion de référence (0,5 par défaut). Pour une variable d'échelle, indiquez un point de coupure.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> La proportion de femmes (0,50) ne différait pas de 0,50 (test binomial exact, *p* = 1,00).

## Kolmogorov-Smirnov à un échantillon

### À quoi sert-il ?
Tester si une variable suit une loi **normale**. Lisez la colonne **Lilliefors** : les paramètres étant estimés sur les données, la signification classique est trop optimiste.

### Quand l'utiliser ?
Pour de petits échantillons, Shapiro-Wilk (menu Explorer) est plus puissant. Pour de grands échantillons, fiez-vous surtout au Q-Q plot.

## Mann-Whitney (2 échantillons indépendants)

### À quoi sert-il ?
Comparer **deux groupes indépendants** à partir des **rangs** : alternative non paramétrique au test t pour échantillons indépendants.

### Quand l'utiliser ?
- Variable dépendante **ordinale** (Likert) ou d'échelle **non normale** avec de petits groupes.
- En présence de valeurs extrêmes.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Le stress ne différait pas entre hommes (*Mdn* = 59,0) et femmes (*Mdn* = 57,8), *U* = 2576,5, *z* = −0,89, *p* = ,375, *r* = ,07.

## Kruskal-Wallis (K échantillons indépendants)

### À quoi sert-il ?
Comparer **trois groupes indépendants ou plus** à partir des rangs : alternative non paramétrique à l'ANOVA à un facteur. Cochez **Dunn** pour savoir quels groupes diffèrent (correction de Bonferroni).

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Le stress différait selon le programme, *H*(2) = 9,00, *p* = ,011, ε² = ,06. Les comparaisons de Dunn indiquent un stress plus faible dans le groupe méditation que dans le groupe contrôle (*p* ajusté = ,014).

## 2 échantillons liés

### À quoi sert-il ?
Comparer **deux mesures sur les mêmes personnes** sans supposer la normalité.

### Quel test ?
- **Wilcoxon** : mesures ordinales ou d'échelle non normales (tient compte du sens et de l'ampleur des changements).
- **Signes** : seulement le sens des changements ; très peu d'hypothèses.
- **McNemar** : deux mesures **dichotomiques** (oui/non avant et après).

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Le stress a diminué entre le début (*Mdn* = 62,6) et la fin (*Mdn* = 58,4) du programme, *z* = −6,14, *p* < ,001, *r* = ,50.

## K échantillons liés

### À quoi sert-il ?
Comparer **trois mesures ou plus sur les mêmes personnes** (ex. trois temps de mesure).

### Quel test ?
- **Friedman** : mesures ordinales ou d'échelle non normales ; W de Kendall comme taille d'effet.
- **Q de Cochran** : mesures **dichotomiques**.

### Après un résultat significatif
Comparez les paires de mesures avec Wilcoxon (ou McNemar) en corrigeant le seuil (Bonferroni : 0,05 / nombre de paires).

## Modèle linéaire général univarié

### À quoi sert-il ?
Étudier l'effet d'**un ou plusieurs facteurs** (ANOVA factorielle, ex. programme × sexe) et, si besoin, de **covariables** (ANCOVA, ex. le stress avant le programme) sur une variable dépendante d'échelle. L'ANOVA factorielle teste chaque effet principal et leur **interaction** ; l'ANCOVA compare les groupes « à niveau de départ égal ».

### Quand l'utiliser ?
- Deux facteurs ou plus croisés : **ANOVA factorielle**.
- Un plan avant/après avec groupe contrôle : une **ANCOVA** sur le score après, en contrôlant le score avant, est souvent plus puissante que la comparaison des différences.

### Conditions d'application
- Normalité des résidus et homogénéité des variances (**Levene**).
- ANCOVA : relation linéaire entre covariable et variable dépendante, et **pentes homogènes** (l'interaction facteur × covariable ne doit pas être significative ; le tableau est fourni automatiquement).
- Les sommes des carrés sont de **type III** (comme SPSS) : chaque effet est testé en contrôlant tous les autres.

### Lecture
Commencez par l'**interaction** : si elle est significative, l'effet d'un facteur dépend de l'autre, et le tracé de profil montre comment. Avec des covariables, lisez les **moyennes marginales estimées** (ajustées), pas les moyennes brutes.

### Si les conditions ne sont pas remplies
Variances inégales : interprétez prudemment les p proches de ,05, ou transformez la variable. Pentes hétérogènes : n'interprétez pas l'ANCOVA ; décrivez la relation dans chaque groupe.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Une ANCOVA contrôlant le stress avant le programme a montré un effet du programme sur le stress après, *F*(2, 146) = 4,89, *p* = ,009, η²p = ,063. Le stress initial était fortement lié au stress final, *F*(1, 146) = 265,85, *p* < ,001, η²p = ,645.

## MANOVA

### À quoi sert-il ?
Comparer des groupes sur **plusieurs variables dépendantes à la fois** (ex. stress après et heures de sommeil). Elle tient compte des corrélations entre ces variables et limite l'inflation du risque d'erreur liée à de multiples ANOVA.

### Quand l'utiliser ?
Quand les variables dépendantes sont conceptuellement liées et modérément corrélées. Si elles ne le sont pas, des ANOVA séparées suffisent.

### Conditions d'application
- Normalité multivariée, absence de valeurs extrêmes multivariées.
- Homogénéité des matrices de covariance (**M de Box** ; on le juge au seuil de ,001 car il est très sensible).
- Plus d'observations que de variables dépendantes dans chaque groupe.

### Lecture
**Λ de Wilks** est la statistique la plus rapportée ; la **trace de Pillai** est la plus robuste si M de Box est significatif ou si les groupes sont de tailles inégales. Si l'effet multivarié est significatif, regardez les ANOVA univariées (tableau des effets inter-sujets) pour savoir quelles variables diffèrent.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Une MANOVA a montré un effet du programme sur l'ensemble formé par le stress après et le sommeil, Λ de Wilks = 0,937, *F*(4, 292) = 2,43, *p* = ,048, η²p = ,032.

## ANOVA à mesures répétées

### À quoi sert-il ?
Comparer les moyennes **d'une même personne mesurée plusieurs fois** (ex. stress avant, après et 3 mois après). Avec un **facteur inter-sujets** (ex. programme), c'est un **plan mixte** : l'interaction temps × groupe dit si l'évolution diffère selon les groupes.

### Quand l'utiliser ?
Trois mesures répétées ou plus (avec deux, un test t apparié suffit), données complètes, une ligne par personne (format large).

### Conditions d'application
- Normalité des différences entre mesures.
- **Sphéricité** (test de Mauchly) : si elle est violée, lisez la ligne **Greenhouse-Geisser** (ou Huynh-Feldt si ε > 0,75). Les tests multivariés (Pillai, Wilks) n'exigent pas la sphéricité.
- Plan mixte : homogénéité des variances (Levene) et des covariances (M de Box) entre groupes.

### Après un résultat significatif
Comparaisons par paires (Bonferroni) entre les mesures ; en plan mixte, **effets simples** du temps dans chaque groupe pour décrire l'interaction.

### Si les conditions ne sont pas remplies
Données manquantes ou mesures à intervalles irréguliers : **modèle linéaire mixte**. Non-normalité marquée avec un seul groupe : **Friedman**.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Une ANOVA mixte (correction de Greenhouse-Geisser) a montré un effet du temps, *F*(1,47, 215,77) = 33,89, *p* < ,001, η²p = ,187, et une interaction temps × programme, *F*(2,94, 215,77) = 8,94, *p* < ,001, η²p = ,108 : le stress a nettement baissé dans le groupe méditation et très peu dans le groupe contrôle.

## Modèle linéaire mixte

### À quoi sert-il ?
Analyser des **mesures répétées** ou des **données emboîtées** (élèves dans des classes, patients dans des hôpitaux) en séparant les effets **fixes** (ce qu'on veut estimer : temps, programme) des effets **aléatoires** (les différences entre sujets ou entre classes).

### Quand l'utiliser ?
- Mesures répétées avec des **données manquantes** : contrairement à l'ANOVA à mesures répétées, le modèle garde toutes les mesures disponibles.
- Nombre ou moments de mesure différents selon les personnes ; temps traité comme une variable continue.
- Données hiérarchiques (groupes de participants).

### Format des données
Une ligne **par mesure** (format long) : identifiant du sujet, numéro de la mesure, valeur. Si vos données ont une colonne par mesure, utilisez **Données › Restructurer (format large → long)**.

### Choix du modèle
- **Constante aléatoire** : chaque sujet a son propre niveau moyen (cas le plus courant).
- **Pente aléatoire** : l'effet d'une covariable (ex. le temps continu) varie d'un sujet à l'autre.
- **REML** pour estimer les variances ; **ML** pour comparer des modèles aux effets fixes différents (AIC, BIC).

### Lecture
Les tests de type III donnent l'effet global de chaque facteur ; la **corrélation intraclasse** (CCI) indique la part de variance due aux différences entre sujets. Une variance aléatoire proche de 0 signale un effet aléatoire inutile.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Un modèle linéaire mixte (REML) avec une constante aléatoire par participant (450 mesures, 150 participants) a montré un effet du moment de mesure, χ²(2) = 67,78, *p* < ,001, et une interaction moment × programme, χ²(4) = 35,75, *p* < ,001 ; CCI = ,795.

## Restructurer les données

### À quoi sert-il ?
Passer du **format large** (une ligne par personne, une colonne par mesure : stress_pre, stress_post, stress_suivi) au **format long** (une ligne par personne et par mesure), nécessaire pour les **modèles mixtes** et pour certains graphiques.

### Comment faire ?
1. Placez les variables répétées **dans l'ordre chronologique**.
2. Indiquez l'identifiant des sujets (sinon un identifiant est créé).
3. Ajoutez les variables fixes à recopier sur chaque ligne (groupe, sexe…).
Un **nouveau jeu de données** est créé ; l'original n'est pas modifié.

## Corrélations partielles

### À quoi sert-il ?
Mesurer la relation entre deux variables **en retirant l'influence d'une ou plusieurs variables de contrôle** (ex. stress après et sommeil, à stress initial égal).

### Quand l'utiliser ?
Quand une troisième variable pourrait expliquer tout ou partie d'une corrélation. Comparez la corrélation partielle à la corrélation d'ordre zéro : si elle diminue nettement, la variable de contrôle explique une partie de la relation.

### Conditions d'application
Celles de Pearson : relations linéaires, variables d'échelle, absence de valeurs extrêmes.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> En contrôlant le stress avant le programme, la corrélation partielle entre le stress après et les heures de sommeil était *r*(147) = −,314, *p* < ,001 (corrélation simple : −,475).

## Régression logistique binaire

### À quoi sert-il ?
Prédire une variable dépendante **à deux modalités** (oui/non, réussite/échec) à partir de prédicteurs continus ou catégoriels. Les résultats s'expriment en **rapports de cotes** (Exp(B)).

### Quand l'utiliser ?
Quand la variable à expliquer est dichotomique (ex. avoir consulté un service d'aide psychologique). Pour plus de deux catégories : **multinomiale** ; pour des catégories ordonnées : **ordinale**.

### Conditions d'application
- Observations indépendantes ; relation linéaire entre prédicteurs continus et le logit.
- Pas de multicolinéarité forte.
- Effectifs suffisants : environ **10 événements par prédicteur** dans la modalité la moins fréquente.

### Lecture
Le **test omnibus** dit si le modèle prédit mieux que le hasard ; le **R² de Nagelkerke** donne une idée de la qualité ; **Hosmer-Lemeshow non significatif** = bon ajustement. Un Exp(B) de 1,09 signifie que chaque unité de plus multiplie la cote par 1,09 (+9 %) ; un Exp(B) < 1 la réduit.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Une régression logistique a prédit la consultation d'un service d'aide psychologique, χ²(3, *N* = 150) = 50,20, *p* < ,001, *R*² de Nagelkerke = ,382, 75,3 % de classements corrects. Le stress (RC = 1,09, IC 95 % [1,06 ; 1,13], *p* < ,001) augmentait la probabilité de consulter et le soutien social la diminuait (RC = 0,58, IC 95 % [0,43 ; 0,78], *p* < ,001).

## Régression logistique multinomiale

### À quoi sert-il ?
Prédire une variable **nominale à plus de deux modalités** (ex. le programme choisi) : chaque modalité est comparée à une **modalité de référence**.

### Quand l'utiliser ?
Variable dépendante catégorielle non ordonnée. Si les catégories sont ordonnées, la **régression ordinale** est plus simple et plus puissante.

### Lecture
Les **tests du rapport de vraisemblance** disent si chaque prédicteur contribue globalement ; le tableau des estimations donne, pour chaque modalité comparée à la référence, les rapports de cotes.

### Points de vigilance
Beaucoup de paramètres (un jeu par modalité) : il faut un échantillon suffisant dans chaque catégorie. Évitez les cellules vides (prédicteurs catégoriels × catégories).

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Une régression logistique multinomiale (référence : sport) a montré que le modèle prédisait le programme suivi, χ²(4, *N* = 150) = 9,82, *p* = ,044, *R*² de Nagelkerke = ,072 ; seul le stress après y contribuait, χ²(2) = 9,62, *p* = ,008.

## Régression ordinale

### À quoi sert-il ?
Prédire une variable dont les modalités sont **ordonnées** (ex. satisfaction de 1 à 5) sans la traiter comme une échelle continue.

### Conditions d'application
- **Hypothèse des droites parallèles** : l'effet des prédicteurs est le même à chaque seuil. Le test doit être **non significatif** ; sinon, envisagez une régression multinomiale.
- Pas de catégories presque vides.

### Lecture
Un coefficient positif signifie que des valeurs plus élevées du prédicteur vont avec des modalités plus élevées de la variable dépendante. Les **seuils** sont les points de coupure entre catégories et s'interprètent rarement.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Une régression ordinale (lien logit) a prédit la satisfaction envers les études, χ²(2, *N* = 150) = 39,90, *p* < ,001, *R*² de Nagelkerke = ,245. Le soutien social y était associé positivement (β = 0,69, RC = 1,99, IC 95 % [1,59 ; 2,50], *p* < ,001).

## Analyse de fiabilité

### À quoi sert-il ?
Vérifier que les items d'une échelle (questionnaire) mesurent **la même chose** : cohérence interne par l'**α de Cronbach** et l'**ω de McDonald**.

### Quand l'utiliser ?
Avant de calculer un score total ou moyen à partir de plusieurs items, et pour chaque sous-échelle séparément si le questionnaire a plusieurs dimensions (voir l'analyse factorielle).

### Lecture
- Repères : α ≥ ,70 acceptable, ≥ ,80 bon, ≥ ,90 excellent (au-delà de ,95, items peut-être redondants).
- Une **corrélation élément-total négative** signale un item formulé à l'envers : recodez-le (Transformer › Recoder, 1 = 5, 2 = 4…) avant de recalculer.
- « α si l'élément est supprimé » montre les items qui affaiblissent l'échelle.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Après inversion de l'item 7, la cohérence interne de l'échelle de stress perçu était bonne (α de Cronbach = ,845, ω de McDonald = ,844, 8 items). Sans cette inversion, α n'était que de ,635.

## Analyse factorielle

### À quoi sert-il ?
Découvrir la **structure** d'un ensemble de variables : combien de dimensions (facteurs) elles mesurent et quels items vont ensemble. L'**ACP** (composantes principales) résume les données ; l'**analyse factorielle exploratoire** (axes principaux, maximum de vraisemblance) cherche les facteurs latents communs.

### Quand l'utiliser ?
Construction ou vérification d'un questionnaire, réduction d'un grand nombre de variables. Visez au moins 5 à 10 observations par variable (150 et plus).

### Étapes
1. **KMO** ≥ ,60 et **Bartlett** significatif : les données s'y prêtent.
2. Nombre de facteurs : l'**analyse parallèle** est le critère le plus fiable ; les valeurs propres > 1 (Kaiser) surestiment souvent.
3. Rotation : **Varimax** (facteurs indépendants) ou **Oblimin / Promax** (facteurs corrélés, plus réaliste en sciences humaines). Avec une rotation oblique, lisez la **matrice des types** (pattern).
4. Nommez chaque facteur d'après les items qui y saturent fortement (≥ ,40) ; repérez les items qui saturent sur plusieurs facteurs.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Une analyse en composantes principales avec rotation oblimin a été conduite sur les 8 items de stress perçu (KMO = ,860 ; Bartlett χ²(28) = 442,49, *p* < ,001). L'analyse parallèle a retenu deux composantes expliquant 65,4 % de la variance : le sentiment de perte de contrôle (items 5 à 8, item 7 en sens inverse) et le sentiment de débordement (items 1 à 4), corrélées à ,47.

## Classification en k-moyennes

### À quoi sert-il ?
Regrouper les observations en **k classes** homogènes à partir de plusieurs variables (ex. profils de stress, de sommeil et de soutien).

### Quand l'utiliser ?
Échantillons moyens à grands, variables d'échelle, nombre de classes à peu près connu. Pour explorer ce nombre, cochez **Comparer 2 à 8 classes** (coude, silhouette) ou faites d'abord une classification hiérarchique.

### Points de vigilance
- **Standardisez** les variables si leurs unités diffèrent.
- La solution dépend du choix de k et des variables : décrivez les classes par leurs **profils** et vérifiez qu'elles ont un sens.
- Les tests F du tableau ANOVA sont seulement descriptifs.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Une classification en k-moyennes (k = 3, variables standardisées) sur le stress après, le sommeil et le soutien social a produit trois profils de 59, 50 et 41 étudiant·es (silhouette moyenne = 0,29) : soutien faible ; stress élevé et sommeil court ; soutien élevé.

## Classification hiérarchique

### À quoi sert-il ?
Construire un **arbre de regroupement** (dendrogramme) en fusionnant pas à pas les observations ou classes les plus proches ; utile pour choisir le nombre de classes.

### Quand l'utiliser ?
Petits à moyens échantillons (jusqu'à quelques centaines d'observations), ou pour regrouper des variables ou des cas nommés.

### Choix de la méthode
**Ward** (le plus courant, classes compactes de tailles proches) ; **liaison moyenne** (compromis) ; la **liaison simple** crée souvent un effet de chaîne. Standardisez les variables d'unités différentes.

### Lecture
Coupez l'arbre là où le **coefficient d'agrégation fait un grand saut** : au-delà, on réunit des classes très différentes. La solution retenue peut servir de point de départ aux k-moyennes.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Une classification hiérarchique ascendante (méthode de Ward, variables standardisées) sur le stress après, le sommeil et le soutien social de 150 étudiant·es suggérait une solution à deux classes.

## Analyse discriminante

### À quoi sert-il ?
Trouver les combinaisons de variables qui **distinguent le mieux des groupes connus** et **classer** les observations dans ces groupes.

### Quand l'utiliser ?
Variable de regroupement catégorielle, prédicteurs d'échelle. La **régression logistique** (binaire ou multinomiale) demande moins de conditions et est souvent préférée pour prédire ; la discriminante reste utile pour décrire ce qui sépare les groupes.

### Conditions d'application
Normalité multivariée, homogénéité des matrices de covariance (**M de Box**, jugé au seuil de ,001), absence de multicolinéarité, au moins 5 observations par variable dans le plus petit groupe.

### Lecture
**Λ de Wilks** teste la séparation ; la **matrice de structure** nomme les fonctions ; les **barycentres** montrent quels groupes chaque fonction oppose ; le taux de classement **en validation croisée** est la vraie mesure de la qualité prédictive (comparez-le au hasard).

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Une analyse discriminante sur le stress après, le sommeil et le stress au suivi distinguait les programmes, Λ de Wilks = 0,844, χ²(6) = 24,73, *p* < ,001, corrélation canonique = ,394 ; la fonction, définie surtout par le stress au suivi, opposait le groupe méditation au groupe contrôle. Le modèle classait correctement 50,0 % des étudiant·es (45,3 % en validation croisée, hasard : 34,2 %).

## Filtrer le signal EEG

### À quoi sert-il ?
Retirer les fréquences qui ne viennent pas du cerveau : les **dérives lentes** (transpiration, mouvements des électrodes) avec la fréquence basse, le **bruit rapide** (muscles, électricité) avec la fréquence haute.

### Quels réglages ?
- **ERP** : 0,1 – 30 ou 40 Hz. Un passe-haut au-dessus de 0,5 Hz déforme les composantes lentes (P300, N400).
- **Analyse fréquentielle** et **ICA** : 1 – 45 Hz.
- Ajoutez un **filtre coupe-bande** à 50 Hz (Europe) ou 60 Hz (Amériques) si un pic secteur reste visible.

### Points de vigilance
Filtrez avant de découper en époques, et rapportez toujours les fréquences de coupure.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Le signal a été filtré entre 0,1 et 40 Hz (filtre FIR à phase nulle), puis un filtre coupe-bande à 50 Hz a été appliqué.

## Filtre coupe-bande

### À quoi sert-il ?
Supprimer le bruit du **secteur électrique** (50 Hz en Europe, 60 Hz en Amérique) et ses harmoniques, visible comme un pic étroit dans le spectre.

## Canaux défectueux

### À quoi sert-il ?
Exclure les électrodes au signal **plat** (mauvais contact) ou **très bruité**. Les repérer : dans la visionneuse (tracé anormal) et dans « Informations sur l'enregistrement », qui signale les canaux suspects. Cliquer sur le nom d'un canal le marque aussi.

### Ensuite
Interpolez-les (Prétraitement › Interpoler) pour garder le même nombre d'électrodes, surtout avant une référence moyenne. Au-delà d'environ 10 % d'électrodes défectueuses, la qualité de l'enregistrement est discutable.

## Re-référencer

### À quoi sert-il ?
Chaque tension EEG est mesurée par rapport à une électrode de référence. Le choix de la référence change la forme des signaux.

### Quel choix ?
- **Référence moyenne** : la plus courante avec 32 électrodes ou plus (interpolez d'abord les canaux défectueux).
- **Mastoïdes** (TP9/TP10, M1/M2) : classique pour certains ERP (N400, P300) ; utilisez la même référence que les études auxquelles vous vous comparez.

## Rééchantillonner

### À quoi sert-il ?
Réduire la fréquence d'échantillonnage (par ex. de 1000 à 250 Hz) pour accélérer les calculs. Gardez au moins trois fois la fréquence la plus haute analysée.

## Analyse en composantes indépendantes

### À quoi sert-il ?
Séparer le signal en sources indépendantes pour retirer les **artefacts** (clignements, mouvements des yeux, cœur) sans supprimer les essais contaminés.

### Comment faire ?
1. Filtrez d'abord (la décomposition est calculée sur une copie filtrée à 1 Hz) et marquez les canaux défectueux.
2. Indiquez le canal **EOG** (ou Fp1/Fp2 à défaut) : les composantes très corrélées avec lui sont proposées au retrait.
3. Vérifiez dans « Résultats » : une composante de clignement a une **topographie frontale** et un décours fait de **pics brefs et amples**.
4. Confirmez les composantes à retirer : une étape « Correction ICA » est ajoutée à la chaîne.

### Points de vigilance
Il faut assez de données (plusieurs minutes). Ne retirez que les composantes clairement artéfactuelles : retirer une composante cérébrale enlève aussi du signal utile.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Les artefacts oculaires ont été corrigés par une analyse en composantes indépendantes (FastICA, 15 composantes) ; une composante corrélée à l'EOG (*r* = ,99) a été retirée.

## Potentiels évoqués (ERP)

### À quoi sert-il ?
Moyenner les essais alignés sur un événement (stimulus, réponse) pour faire apparaître la réponse cérébrale : P1, N1, **P300**, N400…

### Réglages
- **Époque** : par ex. −200 à 800 ms, avec **ligne de base** sur la période avant le stimulus.
- **Rejet** : essais dépassant 100 µV crête à crête (après correction ICA des clignements).
- **Fenêtre de mesure** : choisie **à l'avance** d'après la littérature (P300 : 250 – 500 ms à Pz), pas d'après vos données.

### Lecture
Comparez les courbes des conditions, l'amplitude moyenne dans la fenêtre et la carte topographique. Le test fourni compare les essais d'**un** participant ; pour un groupe, envoyez les amplitudes dans l'affichage des données et utilisez un test t apparié ou une ANOVA à mesures répétées.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> L'amplitude moyenne entre 250 et 500 ms à Pz était plus grande pour les cibles (*M* = 6,56 µV) que pour les stimuli standards (*M* = 1,04 µV), *t*(27,8) = 3,10, *p* = ,004, *d* = 0,86, ce qui correspond à une P300.

## Puissance par bande de fréquences

### À quoi sert-il ?
Décrire l'activité oscillatoire : quelle part de la puissance se trouve en **delta, thêta, alpha, bêta, gamma**, et où sur la tête.

### Quand l'utiliser ?
Enregistrements de repos (yeux ouverts / fermés), comparaisons d'états ou de groupes, asymétrie frontale alpha. Cochez **Par condition** pour calculer la puissance après chaque événement.

### Lecture
La puissance **relative** (% du total) réduit les différences individuelles d'amplitude ; la puissance **absolue** (µV²) garde l'échelle physique. Un alpha postérieur dominant vers 10 Hz est le signe d'un repos éveillé. Un gamma élevé signale souvent des artefacts musculaires.

### Rapporter (APA) – exemple tiré du projet d’entraînement
> La puissance spectrale a été estimée par la méthode de Welch (fenêtres de 2 s) ; la puissance alpha relative (8–13 Hz) était maximale sur les électrodes pariéto-occipitales, avec un pic à 10 Hz.

## Temps-fréquence

### À quoi sert-il ?
Voir comment la puissance de chaque fréquence **évolue autour d'un événement** : désynchronisation (baisse, ERD) ou synchronisation (hausse, ERS). Contrairement à l'ERP, elle capte l'activité induite, non alignée en phase.

### Réglages
Ondelettes de Morlet ; correction de **ligne de base** en log-ratio ou en pourcentage, sinon la carte montre surtout le spectre de fond. Prenez une époque plus large que la période interprétée (effets de bord).

### Rapporter (APA) – exemple tiré du projet d’entraînement
> Une analyse temps-fréquence par ondelettes de Morlet (4–30 Hz) à Pz, exprimée en log-ratio par rapport à la ligne de base, a montré une désynchronisation alpha-bêta après les cibles.

## Importer un enregistrement oculométrique

### Formats acceptés
- **Tobii Pro Lab** : export des données brutes (TSV) avec « Recording timestamp », « Gaze point X/Y » et, si possible, le diamètre des pupilles et « Presented Stimulus name » (un essai par stimulus).
- **EyeLink** : fichier **.asc** converti avec `edf2asc` (gardez les échantillons). Les messages `TRIALID` découpent les essais ; `!V TRIAL_VAR condition …` donne la condition.
- **Pupil Labs** : `gaze_positions.csv` (Pupil Player, coordonnées normalisées converties en pixels) ou `gaze.csv` (Pupil Cloud / Neon).
- **CSV générique** : colonnes `time` (ms), `x`, `y` (pixels, origine en haut à gauche), et facultativement `pupil`, `trial`, `condition`.

### Géométrie de l'écran
La taille de l'écran (pixels et centimètres) et la **distance œil-écran** servent à convertir les pixels en **degrés d'angle visuel**. Les seuils de détection et la taille conseillée des zones s'expriment en degrés : une distance fausse fausse les fixations.

## Géométrie de l'écran

### À quoi sert-elle ?
Convertir les distances à l'écran en degrés d'angle visuel (1° ≈ la largeur d'un pouce à bout de bras). Mesurez la **largeur visible** de l'image (sans le cadre) et la distance entre les yeux et l'écran au moment de l'enregistrement.

## Détection des fixations

### I-VT ou I-DT ?
- **I-VT (vitesse)** : un échantillon appartient à une fixation si le regard bouge moins vite que le seuil (30 °/s par défaut, comme Tobii). Recommandé à partir de 120 Hz.
- **I-DT (dispersion)** : une fixation est une suite d'échantillons qui restent dans une petite zone (1° par défaut) pendant au moins la durée minimale. Plus robuste pour les oculomètres lents (30 à 60 Hz).

### Durée minimale
60 à 100 ms. Des fixations très courtes sont souvent du bruit ; les fixations proches dans le temps et l'espace sont fusionnées.

### Rapporter (APA)
> Les fixations ont été identifiées avec l'algorithme I-VT (seuil de 30 °/s, durée minimale de 60 ms).

## Zones d'intérêt (AOI)

### À quoi sert-il ?
Mesurer, pour chaque partie définie d'un stimulus (visage, texte, produit, prix) :
- **TTFF** (time to first fixation) : délai avant le premier regard, indice de **capture de l'attention** ;
- **durée de la première fixation** ;
- **temps total de fixation** (dwell time) et **% du temps de l'essai** : intérêt ou difficulté de traitement ;
- **nombre de fixations**, de **visites** et de **revisites**.

### Bonnes pratiques
- Définissez les zones **avant** de regarder les données, d'après vos hypothèses.
- Laissez une **marge** d'environ 1° autour des objets (précision de l'oculomètre : 0,5 à 1°).
- Les zones peuvent être communes à tous les essais, propres à une condition ou à un essai.

### Pour un groupe
Le tableau par condition compare les essais **d'un participant**. Pour une étude, envoyez les mesures dans l'affichage des données, calculez la moyenne par participant, puis utilisez un test t apparié ou une ANOVA à mesures répétées.

### Rapporter (APA) – exemple tiré du projet d'entraînement
> Le temps total de fixation sur le visage était plus long lorsque le visage regardait le spectateur (*M* = 1829 ms) que lorsqu'il regardait le produit (*M* = 760 ms), alors que le produit était davantage regardé dans ce second cas.

## Carte de chaleur

### À quoi sert-elle ?
Représenter où le regard s'est **attardé**, en additionnant les fixations pondérées par leur durée puis en les lissant (1,5° par défaut). Une carte par image de stimulus.

### Limites
C'est une **description** : elle masque l'ordre du regard, le nombre de participants et la variabilité. Pour comparer des conditions, utilisez les mesures par zone d'intérêt.

## Pupillométrie

### À quoi sert-elle ?
La pupille se dilate avec l'**effort mental**, l'**éveil émotionnel** et la surprise, avec 0,5 à 2 s de délai. On mesure la **variation** par rapport à une ligne de base prise au début de chaque essai.

### Réglages
- **Ligne de base** : 200 ms au début de l'essai (correction soustractive).
- **Fenêtre de mesure** : là où la réponse est attendue (500 à 3000 ms par défaut).
- Les clignements sont interpolés.

### Précautions
La pupille répond d'abord à la **lumière** : ne comparez que des stimuli de même luminance et contraste, sous un éclairage constant. Ne comparez jamais des tailles absolues entre personnes.

### Rapporter (APA)
> Le diamètre pupillaire, corrigé par une ligne de base de 200 ms, a davantage augmenté entre 500 et 3000 ms dans la condition A (*M* = … mm) que dans la condition B (*M* = … mm), *t*(…) = …, *p* … .

## Générateur de graphiques

### Quel graphique ?
- **Histogramme** : distribution d'une variable d'échelle.
- **Boîte à moustaches** : médiane, dispersion et valeurs atypiques, idéal pour comparer des groupes.
- **Nuage de points** : relation entre deux variables d'échelle (avant une corrélation ou une régression).
- **Barres** : effectifs d'une variable catégorielle ou moyennes par groupe.
- **Barres d'erreur** : moyennes par groupe avec leur intervalle de confiance à 95 %.
- **Lignes** : évolution selon une variable ordonnée (temps).
- **Secteurs** : parts d'un tout, avec 5 catégories au plus.

### Bonnes pratiques
Axes titrés avec les unités, axe vertical des barres à partir de 0, pas d'effets 3D. Un graphique décrit, un test conclut.
