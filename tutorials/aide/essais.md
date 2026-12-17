# Aide – Essais cliniques randomisés

Chaque section porte le titre exact de la boîte de dialogue correspondante.

## Plan de randomisation

### À quoi sert-il ?
Préparer la **liste d'allocation** d'un essai randomisé, puis attribuer un bras à chaque participant au moment de son inclusion, comme le module de randomisation de REDCap. La liste est générée une fois, à partir d'une **graine** consignée : on peut la reproduire à l'identique.

### Quand l'utiliser ?
Avant de recruter le premier participant. Choisissez :
- **les bras et le ratio** (1:1 le plus souvent ; 2:1 si l'on veut plus d'information sur l'intervention) ;
- **la méthode** : la randomisation simple convient aux grands essais ; les **blocs permutés** garantissent des bras équilibrés à tout moment, ce qui est préférable dans les petits essais ;
- **des tailles de bloc variables** (ex. 4 et 6), pour que l'équipe ne puisse pas deviner le bras suivant ;
- **la stratification** sur un ou deux facteurs fortement pronostiques (site, sévérité). Trop de strates vident les blocs et annulent l'intérêt de la méthode.

### Conditions d'application
- **Allocation dissimulée** : la personne qui recrute ne doit pas connaître le prochain bras. Seule la personne responsable de la randomisation exporte la liste complète (export consigné).
- La randomisation est **définitive** : un participant n'est jamais randomisé deux fois.
- En aveugle, l'équipe ne voit que les **codes** (A, B). La **levée d'aveugle** est réservée aux urgences, avec un motif écrit dans le journal d'audit.

### Lecture
Le panneau de gauche résume le plan et les rangs restants par strate. Le **rapport d'équilibre** (menu Rapports) compte les participants par bras et par strate ; avec des blocs, l'écart dans une strate ne dépasse jamais la moitié de la plus grande taille de bloc.

### Rapporter (APA) – exemple tiré du projet d'entraînement
> Les participants ont été répartis 1:1 entre l'application TCC-I et les conseils d'hygiène du sommeil par une randomisation en blocs permutés de taille 4 ou 6, stratifiée par site, générée par ordinateur (graine consignée). L'allocation était dissimulée jusqu'à l'inclusion.

## Taille d'échantillon

### À quoi sert-il ?
Calculer **combien de participants** il faut pour avoir de bonnes chances (la **puissance**, souvent 80 ou 90 %) de détecter l'effet visé au seuil α choisi.

### Quand l'utiliser ?
Au moment d'écrire le protocole, avant tout recrutement. Il faut fixer :
- l'**effet minimal cliniquement important** (différence de moyennes, ou proportions attendues dans chaque bras) ;
- la **variabilité** du critère (écart type, tiré d'études antérieures) ;
- α (0,05 bilatéral en supériorité ; 0,025 unilatéral en non-infériorité) et la puissance ;
- le taux d'**abandons** anticipé et, pour un essai en grappes, la taille des grappes et le **CCI**.

### Conditions d'application
Le calcul repose sur des hypothèses : un écart type sous-estimé ou un effet surestimé donne un essai trop petit. Faites varier les hypothèses (courbe de puissance) et justifiez-les dans le protocole (CONSORT, item 7a).

### Lecture
Le tableau donne l'effectif à analyser, puis l'effectif à **recruter** une fois les abandons (et l'effet de plan des grappes) pris en compte. La courbe montre la puissance obtenue pour d'autres effectifs.

### Rapporter (APA) – exemple tiré du projet d'entraînement
> Pour détecter une différence de 3 points sur l'ISI (écart type 6) avec une puissance de 80 % (α = 0,05, bilatéral), 64 participants par bras étaient nécessaires ; avec 15 % d'abandons anticipés, l'objectif de recrutement était de 152 participants.

## Diagramme CONSORT

### À quoi sert-il ?
Montrer le **parcours des participants** : évalués pour l'éligibilité, exclus, randomisés, ayant reçu l'intervention allouée, perdus de vue et analysés dans chaque bras. Il est exigé par la plupart des revues.

### Quand l'utiliser ?
Pour tout essai randomisé, au moment de rédiger les résultats. Renseignez le nombre de personnes évaluées et exclues (ces informations viennent du registre de recrutement), le bras, le critère principal (une valeur manquante = perdu de vue) et, si vous l'avez, une variable d'adhésion (1 = intervention reçue).

### Conditions d'application
Les effectifs doivent correspondre exactement à ceux des analyses. Donnez les motifs des exclusions et des pertes de vue.

### Lecture
Des pertes de vue **différentes d'un bras à l'autre** sont un signal d'alerte : elles peuvent biaiser la comparaison. Comparez alors les perdus de vue aux autres et envisagez une imputation multiple.

### Rapporter (APA) – exemple tiré du projet d'entraînement
> Sur 240 personnes évaluées, 80 ont été exclues et 160 randomisées (80 par bras). Douze participants du bras contrôle et 15 du bras TCC-I n'ont pas fourni le critère principal à 12 semaines (figure 1).

## Tableau 1 (caractéristiques initiales)

### À quoi sert-il ?
Décrire les participants de chaque bras **au départ** (âge, sexe, sévérité initiale…), pour que le lecteur juge à qui les résultats s'appliquent et si les bras sont comparables.

### Quand l'utiliser ?
Dans tout article d'essai randomisé. Choisissez les caractéristiques démographiques et les facteurs pronostiques du critère principal.

### Conditions d'application
- **Pas de valeurs p** : après une randomisation, les différences initiales sont par définition dues au hasard ; un test ne dit rien d'utile (CONSORT, item 15).
- On juge l'**ampleur** du déséquilibre par la **différence standardisée** ; au-delà de |0,10|, un facteur pronostique mérite un ajustement.

### Lecture
Moyenne (ÉT) pour les variables symétriques, médiane [écart interquartile] pour les variables asymétriques, n (%) pour les variables catégorielles.

### Rapporter (APA) – exemple tiré du projet d'entraînement
> Les caractéristiques initiales étaient comparables entre les bras (tableau 1) ; la plus grande différence standardisée concernait l'âge (d = −0,17).

## Critère continu (ANCOVA)

### À quoi sert-il ?
Estimer l'**effet de l'intervention** sur un critère continu (score, mesure biologique) : différence de moyennes entre bras, avec son intervalle de confiance.

### Quand l'utiliser ?
Pour le critère principal d'un essai à groupes parallèles. Si le critère a été mesuré **avant** l'intervention, mettez cette mesure en covariable : l'**ANCOVA** est plus précise que la comparaison des moyennes finales et que celle des changements. Ajoutez les facteurs de stratification de la randomisation.

### Conditions d'application
- **Intention de traiter** (analyse principale) : tous les participants randomisés, dans leur bras d'origine. L'analyse **per protocole** n'est qu'une analyse de sensibilité.
- **Données manquantes** : l'analyse en cas complets suppose qu'elles manquent au hasard ; l'**imputation multiple** (20 jeux, équations chaînées) utilise les autres variables pour les compléter et garde tous les participants.
- Résidus approximativement normaux ; relation linéaire entre la mesure initiale et le critère.

### Lecture
Lisez la **différence ajustée** et son IC : l'intervalle donne les effets compatibles avec les données. Le d exprime l'effet en écarts types.

### Rapporter (APA) – exemple tiré du projet d'entraînement
> En intention de traiter, après ajustement sur le score initial, le score ISI à 12 semaines était plus faible de 3,75 points dans le bras TCC-I que dans le bras contrôle (IC 95 % [−5,06 ; −2,45], *p* < ,001, d = −0,65). Les résultats étaient semblables après imputation multiple des données manquantes (−3,72 [−5,05 ; −2,39]).

## Critère binaire (risques)

### À quoi sert-il ?
Comparer la **fréquence d'un événement** (rémission, guérison, rechute, décès) entre bras, avec des mesures absolues et relatives de l'effet.

### Quand l'utiliser ?
Quand le critère principal est oui/non. Indiquez la valeur qui code l'événement et s'il est favorable (rémission) ou défavorable (rechute) : le nombre de sujets à traiter est alors un NST (bénéfice) ou un NNN (nuisance).

### Conditions d'application
- Effectifs attendus d'au moins 5 par case pour le χ² ; sinon le test exact de Fisher est utilisé automatiquement.
- Un rapport de cotes ajusté (régression logistique) peut tenir compte des facteurs pronostiques.

### Lecture
- **Différence de risques** : écart absolu, en points de pourcentage ;
- **Risque relatif** : rapport des risques (2 = deux fois plus fréquent) ;
- **Rapport de cotes** : proche du RR quand l'événement est rare, plus grand sinon ;
- **Nombre de sujets à traiter** : combien de personnes traiter pour un événement de plus (ou de moins).

### Rapporter (APA) – exemple tiré du projet d'entraînement
> À 12 semaines, 22 participants sur 65 (33,8 %) du bras TCC-I et 10 sur 68 (14,7 %) du bras contrôle étaient en rémission (différence de risques 19,1 %, IC 95 % [4,6 ; 32,9] ; RR = 2,30, IC 95 % [1,18 ; 4,48]) ; il fallait traiter environ 5 personnes pour obtenir une rémission de plus.

## Analyse de survie (Kaplan-Meier, Cox)

### À quoi sert-il ?
Analyser le **délai jusqu'à un événement** (rechute, décès, sortie d'étude) quand certains participants ont un suivi incomplet : on sait seulement qu'ils n'avaient pas eu l'événement à la fin de leur suivi (**censure**).

### Quand l'utiliser ?
Quand le critère est un délai et que les durées de suivi diffèrent. Il faut une variable de durée et une variable d'événement (1 = événement, 0 = censuré).

### Conditions d'application
- Censure **non informative** : les personnes perdues de vue ne doivent pas avoir un risque différent des autres.
- Le modèle de Cox suppose des **risques proportionnels** (le HR reste constant au cours du temps) ; un avertissement apparaît si les résidus de Schoenfeld varient avec le temps. Des courbes qui se croisent sont un autre signe d'alerte.

### Lecture
Les **courbes de Kaplan-Meier** décrivent la proportion de participants encore sans événement ; la **médiane** est le temps où la moitié a eu l'événement. Le **log-rank** compare les courbes ; le **HR** de Cox résume l'effet (HR < 1 : événement plus tardif ou moins fréquent).

### Rapporter (APA) – exemple tiré du projet d'entraînement
> Pendant le suivi, la rechute était moins fréquente dans le bras TCC-I (médiane 52 semaines contre 26) ; log-rank χ²(1) = 10,33, *p* = ,001 ; HR = 0,52, IC 95 % [0,34 ; 0,78].

## Suivi longitudinal (bras × temps)

### À quoi sert-il ?
Analyser un critère mesuré **plusieurs fois** (au départ, à 6 et à 12 semaines) et dire si son évolution diffère selon le bras, en estimant l'écart entre bras à chaque temps.

### Quand l'utiliser ?
Quand le protocole prévoit plusieurs visites. Les mesures doivent être en format large (une colonne par temps, dans l'ordre chronologique). Le modèle linéaire mixte garde les participants qui ont manqué une visite, contrairement à l'ANOVA à mesures répétées.

### Conditions d'application
- Données manquantes supposées **au hasard conditionnellement aux mesures observées** (MAR).
- Le critère principal (par ex. l'écart à 12 semaines) doit être choisi avant l'analyse ; l'interaction teste l'ensemble du profil.

### Lecture
Le test de l'interaction **bras × temps** dit si les évolutions diffèrent ; le tableau des différences dit **quand** l'écart apparaît. Au temps initial, la différence doit être proche de 0 (randomisation).

### Rapporter (APA) – exemple tiré du projet d'entraînement
> Un modèle linéaire mixte a montré une interaction bras × temps significative, χ²(2) = 35,82, *p* < ,001 : l'écart entre les bras était de −2,41 points à 6 semaines et de −3,51 points à 12 semaines (IC 95 % [−5,15 ; −1,87]).

## Analyse en sous-groupes

### À quoi sert-il ?
Examiner si l'effet de l'intervention **varie** selon une caractéristique (sexe, site, sévérité initiale), avec un **graphique en forêt**.

### Quand l'utiliser ?
Pour quelques sous-groupes **prévus au protocole** et justifiés. Les sous-groupes découverts après coup sont des hypothèses.

### Conditions d'application
- La seule preuve d'une hétérogénéité est le **test d'interaction**, pas le fait qu'un sous-groupe soit significatif et l'autre non.
- Chaque test d'interaction supplémentaire augmente le risque de faux positif ; les sous-groupes ont peu de puissance.

### Lecture
Chaque ligne donne l'effet dans un sous-groupe et son IC. Si les intervalles se recouvrent autour de l'effet global et que l'interaction n'est pas significative, l'effet global s'applique à tous.

### Rapporter (APA) – exemple tiré du projet d'entraînement
> L'effet de la TCC-I ne différait pas selon le sexe (interaction *p* = ,561) ni selon le site (*p* = ,830 ; figure 2).

## Non-infériorité / équivalence

### À quoi sert-il ?
Montrer qu'une intervention (moins chère, mieux tolérée, plus simple) **n'est pas moins efficace** que la référence au-delà d'une **marge** fixée (non-infériorité), ou qu'elle ne diffère pas au-delà de ± la marge (équivalence).

### Quand l'utiliser ?
Quand l'objectif n'est pas de faire mieux, mais pas pire. La marge doit être fixée **avant l'essai** (perte d'efficacité cliniquement acceptable, souvent une fraction de l'effet connu de la référence).

### Conditions d'application
- Non-infériorité : test unilatéral au seuil de 2,5 %, lu sur la borne de l'**IC bilatéral à 95 %**. Équivalence : deux tests unilatéraux (TOST), lus sur l'**IC à 90 %**.
- Analysez en intention de traiter **et** per protocole : la conclusion doit tenir dans les deux.
- Indiquez si une valeur plus élevée ou plus faible du critère est meilleure.

### Lecture
La non-infériorité est démontrée si toute la partie défavorable de l'intervalle reste en deçà de la marge. Si l'intervalle exclut aussi 0 du côté favorable, la supériorité peut être affirmée. Un essai de supériorité non significatif ne prouve **jamais** l'équivalence.

### Rapporter (APA) – exemple tiré du projet d'entraînement
> Avec une marge de non-infériorité de 2 points ISI, la borne supérieure de l'IC à 95 % de la différence (−1,49) était inférieure à la marge : l'application TCC-I était non inférieure aux conseils d'hygiène du sommeil.

## Essai croisé 2×2

### À quoi sert-il ?
Analyser un essai où **chaque participant reçoit les deux traitements**, dans un ordre tiré au sort (séquence AB ou BA). Chaque personne étant son propre témoin, il faut beaucoup moins de participants.

### Quand l'utiliser ?
Pour une maladie chronique **stable** et des traitements à effet **réversible** (douleur chronique, hypertension). Les données sont en format large : séquence, mesure en période 1, mesure en période 2.

### Conditions d'application
- Une **période de sevrage** (washout) suffisante entre les périodes, pour éviter l'**effet de report**.
- Le test de report a peu de puissance (seuil de 10 %) : il ne remplace pas une bonne conception.

### Lecture
L'effet du traitement (méthode de Hills et Armitage) est la moitié de la différence, entre séquences, des écarts période 1 − période 2. L'effet de période indique une évolution spontanée entre les périodes.

### Rapporter (APA) – exemple tiré du projet d'entraînement
> Dans cet essai croisé 2×2 (n = 24), la douleur était plus faible de 1,30 point sous l'antalgique que sous placebo (IC 95 % [−1,79 ; −0,81], *t*(22) = −5,52, *p* < ,001) ; aucun effet de report n'a été détecté (*p* = ,259).

## Essai randomisé en grappes

### À quoi sert-il ?
Analyser un essai où l'on randomise des **groupes** (écoles, cliniques, villages) plutôt que des personnes, souvent pour éviter la contamination entre bras.

### Quand l'utiliser ?
Quand la variable de randomisation est attribuée à toute une grappe. Il faut une variable de grappe, le bras et le critère individuel.

### Conditions d'application
- Les membres d'une grappe se ressemblent : la **corrélation intra-grappe (CCI)** gonfle la variance par l'**effet de plan**. Ignorer les grappes donne des p faussement petits.
- Avec peu de grappes (moins d'une quinzaine par bras), préférez des tests prudents (analyse des moyennes de grappes).

### Lecture
Le tableau compare trois analyses : le **modèle mixte** (recommandé), l'analyse des **moyennes de grappes** (simple et robuste) et la régression ordinaire (incorrecte, présentée pour montrer l'erreur). L'effectif efficace dit à combien de personnes indépendantes l'essai équivaut.

### Rapporter (APA) – exemple tiré du projet d'entraînement
> Seize écoles (401 élèves) ont été randomisées. Une analyse en modèle mixte tenant compte du regroupement (CCI = 0,130) a montré un bien-être plus élevé de 6,61 points dans les écoles du programme (IC 95 % [1,92 ; 11,29], *p* = ,006).
