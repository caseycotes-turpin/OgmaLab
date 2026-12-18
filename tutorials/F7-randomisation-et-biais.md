---
id: F7-randomisation-et-biais
parcours: F
ordre: 7
titre: Base de connaissances : randomisation, aveugle et risque de biais
durée: 15 min
---

## Les méthodes de randomisation

- **Randomisation simple** : chaque participant est tiré au sort indépendamment, comme à pile ou face. Imprévisible, mais les bras peuvent être déséquilibrés en taille dans les petits essais (en dessous d'environ 100 participants).
- **Blocs permutés** : dans chaque bloc (par exemple 4), autant d'allocations à chaque bras, dans un ordre aléatoire. Les bras restent équilibrés tout au long du recrutement. Des **tailles de bloc variables et cachées** (4 ou 6) empêchent de deviner la prochaine allocation.
- **Stratification** : une liste en blocs par strate (site, sexe, sévérité) garantit l'équilibre sur ces facteurs. Limitez-vous à quelques facteurs importants : avec trop de strates, beaucoup restent à moitié remplies et l'équilibre se perd.
- **Minimisation** : chaque nouveau participant est attribué, avec une forte probabilité, au bras qui réduit le plus le déséquilibre sur plusieurs facteurs. Utile avec de nombreux facteurs pronostiques ; il faut conserver une part de hasard pour rester imprévisible.
- **Randomisation adaptative à la réponse** : la probabilité d'allocation penche vers le bras qui semble le meilleur ; réservée à des plans adaptatifs prévus avec un statisticien.

OgmaLab propose la randomisation simple et les blocs permutés, stratifiés ou non (espace **🎲 Essais**, leçons F1 et F2).

:::avancé
Analysez en ajustant sur les facteurs de stratification ou de minimisation (par exemple en covariables de l'ANCOVA) : la randomisation les a équilibrés volontairement, et ne pas en tenir compte donne des erreurs types trop grandes.
:::

## Dissimuler l'allocation

La **dissimulation de l'allocation** (allocation concealment) empêche la personne qui recrute de connaître le **prochain** bras avant l'inclusion. Sans elle, un recruteur peut, même sans le vouloir, inclure ou retarder certains patients selon le bras à venir : c'est un biais de sélection, et il fausse la comparaison dès le départ.

Méthodes sûres : randomisation **centralisée** (service téléphonique ou web, comme l'espace Essais d'OgmaLab, qui ne révèle le bras qu'une fois le participant inscrit) ; à défaut, enveloppes opaques, scellées et numérotées.

Ne confondez pas avec l'**aveugle**, qui intervient **après** la randomisation.

## L'aveugle (insu)

L'aveugle consiste à cacher le bras attribué à certaines personnes pendant l'essai :

- les **participants** (les attentes changent les réponses, surtout pour les critères subjectifs) ;
- les **intervenants** (ils pourraient traiter différemment les deux bras) ;
- les **évaluateurs du critère** (leur jugement pourrait être influencé) ;
- les **analystes** (choix d'analyse orientés par le résultat).

Plutôt que « simple » ou « double aveugle », termes ambigus, précisez **qui** était aveugle. Quand l'aveugle des participants est impossible (psychothérapie, chirurgie, exercice), on peut presque toujours garder l'**évaluateur** aveugle.

La **levée de l'aveugle** d'urgence doit rester possible et être tracée (leçon F2 : journal d'audit).

## Le risque de biais (RoB 2)

L'outil **RoB 2** de Cochrane évalue un essai randomisé selon cinq domaines :

1. le **processus de randomisation** (séquence aléatoire, dissimulation, déséquilibres initiaux) ;
2. les **écarts aux interventions prévues** (aveugle, co-interventions, observance) ;
3. les **données manquantes** sur le critère ;
4. la **mesure du critère** (évaluateur aveugle, mesure identique dans les bras) ;
5. la **sélection du résultat rapporté** (critère et analyse annoncés à l'avance ?).

Chaque domaine est jugé « risque faible », « quelques inquiétudes » ou « risque élevé ». Concevoir l'essai en pensant à ces cinq domaines est le meilleur moyen d'éviter un jugement défavorable dans une revue systématique.

:::débutant
Moyen mnémotechnique : **avant** l'inclusion, on dissimule l'allocation ; **après** l'inclusion, on maintient l'aveugle ; **à la fin**, on analyse tout le monde dans son bras (intention de traiter) et on rapporte le critère annoncé.
:::

## Quiz

### Quelle méthode garde les bras équilibrés tout au long du recrutement ?
- [ ] la randomisation simple
- [x] les blocs permutés
- [ ] la randomisation adaptative à la réponse
> Chaque bloc complet contient autant d'allocations dans chaque bras.

### Un recruteur connaît la prochaine allocation et retarde l'inclusion d'un patient très malade. Quel problème ?
- [x] un défaut de dissimulation de l'allocation, d'où un biais de sélection
- [ ] un défaut d'aveugle de l'évaluateur
- [ ] un problème de données manquantes
> La dissimulation protège la séquence **avant** l'inclusion ; l'aveugle intervient après.

### Dans un essai de psychothérapie, qui peut presque toujours rester aveugle ?
- [ ] le participant
- [ ] le thérapeute
- [x] la personne qui évalue le critère
> Faire évaluer le critère par une personne qui ignore le bras limite le biais de mesure.

### Que juge le domaine 5 de RoB 2 ?
- [ ] la qualité de la randomisation
- [x] la sélection du résultat rapporté parmi plusieurs critères ou analyses possibles
- [ ] les abandons
> D'où l'importance d'enregistrer l'essai et son plan d'analyse avant de voir les données.
