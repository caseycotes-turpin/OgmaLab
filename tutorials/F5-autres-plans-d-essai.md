---
id: F5-autres-plans-d-essai
parcours: F
ordre: 5
titre: Autres plans d'essai : non-infériorité, croisé, grappes
durée: 30 min
---

## Un plan, une analyse

Tous les essais ne comparent pas deux groupes parallèles pour montrer une supériorité :

- **Non-infériorité** : on veut montrer qu'une intervention plus simple ou moins coûteuse **n'est pas moins bonne** que la référence au-delà d'une **marge** fixée à l'avance.
- **Essai croisé** : chaque participant reçoit **les deux traitements**, dans un ordre tiré au sort (AB ou BA), séparés par une période de sevrage. Chacun est son propre témoin.
- **Essai en grappes** : on randomise des **groupes** (écoles, cliniques). Les membres d'une grappe se ressemblent (**corrélation intra-grappe**), ce qui réduit l'information.

:::débutant
En non-infériorité, l'absence de différence significative ne suffit pas : il faut que **tout l'intervalle de confiance** reste du bon côté de la marge.
:::

:::avancé
Effet de plan d'un essai en grappes : 1 + (m − 1) × CCI. Avec des grappes de 25 et un CCI de 0,13, chaque grappe vaut à peine plus de 6 personnes indépendantes. Dans un essai croisé, le test de report (somme des deux périodes) a peu de puissance : c'est la durée du sevrage qui protège contre le report.
:::

## Étape : Tester la non-infériorité
cible: quant_menus
vérifier: resultat "Essais cliniques – Non-infériorité / équivalence" isi_12sem

Gardez le jeu **Essai SOMMEIL**. Supposons qu'on veuille seulement montrer que l'application n'est pas moins bonne que les conseils. Menu **Analyse › Essais cliniques › Non-infériorité / équivalence…**

- Critère : **isi_12sem** ; bras : **bras** ; hypothèse : **Non-infériorité** ; type : **Moyenne**
- Bras de contrôle : **1** ; bras évalué : **2** ; marge : **2**
- Quelle valeur est meilleure ? **Une valeur plus faible** (moins d'insomnie) ; **OK**.

Où se situe l'intervalle par rapport à la marge (pointillés) ?

## Étape : Analyser un essai croisé
cible: quant_jeu
vérifier: resultat "Essais cliniques – Essai croisé 2×2" douleur_p1

Choisissez le jeu **Essai croisé – douleur (entraînement, fictif)**. Menu **Analyse › Essais cliniques › Essai croisé 2×2…**

- Séquence : **sequence** ; période 1 : **douleur_p1** ; période 2 : **douleur_p2**
- Valeur de la séquence « A puis B » : **1** ; traitement A : **Antalgique** ; traitement B : **Placebo** ; **OK**.

## Étape : Analyser un essai en grappes
cible: quant_jeu
vérifier: resultat "Essais cliniques – Essai randomisé en grappes" ecole

Choisissez le jeu **Essai en grappes – écoles (entraînement, fictif)**. Menu **Analyse › Essais cliniques › Essai randomisé en grappes…**

- Critère : **bienetre** ; bras : **bras** ; grappe : **ecole** ; **OK**.

Comparez l'erreur type du modèle mixte à celle de la régression qui ignore les écoles.

## Interpréter

Dans l'essai SOMMEIL, l'intervalle de la différence reste bien en deçà de la marge de 2 points : la non-infériorité est démontrée, et comme il exclut aussi 0, la supériorité l'est également. Dans l'essai croisé, la douleur baisse d'environ **1,3 point** sous antalgique, sans effet de report détecté, avec seulement 24 participants. Dans l'essai en grappes, le CCI d'environ 0,13 multiplie la variance par 4 : la régression ordinaire donnerait une erreur type presque deux fois trop petite, d'où l'importance du modèle mixte.

Gabarit APA (avec **vos** valeurs) :

> Avec une marge de non-infériorité de … points, la borne supérieure de l'IC à 95 % (…) était inférieure à la marge. Dans l'essai croisé 2×2 (n = …), la différence entre traitements était de … (IC 95 % […], *t*(…) = …, *p* …). Dans l'essai en grappes (… écoles, CCI = …), le programme augmentait le bien-être de … points (IC 95 % […], *p* …).

## Quiz

### Un essai de supériorité non significatif montre-t-il que les traitements sont équivalents ?
- [ ] oui, puisque p > 0,05
- [x] non : seul un essai d'équivalence, avec une marge fixée, peut le montrer
- [ ] oui, si l'effectif est grand
> L'absence de preuve d'une différence n'est pas une preuve d'absence de différence.

### Quand un essai croisé est-il inadapté ?
- [ ] pour une douleur chronique stable
- [x] pour une maladie qui guérit ou un traitement à effet durable
- [ ] quand l'effectif est petit
> Le participant doit revenir à son état de départ avant la deuxième période.

### Pourquoi ignorer les grappes est-il une erreur ?
- [ ] parce que l'effet estimé est toujours faux
- [x] parce que l'erreur type est sous-estimée, ce qui donne des p trop petits
- [ ] parce que le modèle ne converge pas
> L'estimation de l'effet change peu, mais la précision est surestimée.
