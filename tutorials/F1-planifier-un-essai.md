---
id: F1-planifier-un-essai
parcours: F
ordre: 1
titre: Planifier un essai randomisé
durée: 25 min
---

## Pourquoi randomiser ?

Un **essai contrôlé randomisé** (ECR) compare une intervention à une référence (placebo, soins habituels) en tirant au sort le bras de chaque participant. Le hasard répartit de la même façon, dans les deux bras, tout ce qui influence le résultat, **y compris ce qu'on ne mesure pas** : la différence observée à la fin peut alors être attribuée à l'intervention.

Dans ce parcours, vous suivez un essai fictif : l'**essai SOMMEIL** compare une application de **thérapie cognitivo-comportementale de l'insomnie** (TCC-I) à de simples conseils d'hygiène du sommeil. Le critère principal est la sévérité de l'insomnie (**ISI**, 0 à 28) après 12 semaines.

Deux décisions se prennent **avant** le premier participant :

1. **Combien** de participants faut-il ? (taille d'échantillon)
2. **Comment** les répartir ? (plan de randomisation)

:::débutant
La **puissance** est la probabilité de détecter l'effet s'il existe vraiment. Avec 80 % de puissance, un essai sur cinq passerait à côté d'un effet réel : c'est pourquoi un essai trop petit est un gaspillage, et parfois un problème éthique.
:::

:::avancé
L'effet visé doit être le **plus petit effet cliniquement important** (pour l'ISI, environ 3 à 6 points), pas l'effet espéré. L'écart type vient d'études antérieures ; prenez une valeur prudente. Le calcul et ses hypothèses figurent dans le protocole et l'article (CONSORT 7a).
:::

## Étape : Calculer la taille d'échantillon
cible: quant_menus
vérifier: resultat "Essais cliniques – Taille d'échantillon"

Dans la barre de gauche, ouvrez l'espace **📈 Quantitatif**, puis le menu **Analyse › Essais cliniques › Taille d'échantillon…**

- Type de critère : **Moyenne (variable continue)** ; plan : **Supériorité (test bilatéral)**
- Différence attendue entre les moyennes : **3** ; écart type du critère : **6**
- α : **0,05** ; puissance : **0,80** ; ratio : **1** ; taux d'abandon : **0,15**
- **OK**

Combien de participants faut-il **analyser** par bras ? Combien faut-il en **recruter** ?

## Étape : Ouvrir l'espace Essais
cible: onglet:Randomisation
vérifier: onglet Randomisation

Dans la barre de gauche, cliquez sur **🎲 Essais** : la page **🎲 Randomisation** s'ouvre. C'est ici que l'on prépare la liste d'allocation et que l'on randomise les participants, comme dans le module de randomisation de REDCap.

## Étape : Créer le plan de randomisation
cible: rando_liste
vérifier: rando_essai strates

Cliquez sur **➕ Nouvel essai…** et remplissez le plan :

- Nom : **Essai SOMMEIL**
- Bras : **Hygiène du sommeil** (code **A**, ratio 1) et **Application TCC-I** (code **B**, ratio 1)
- Méthode : **Blocs permutés** ; tailles de bloc : **4, 6** ; cochez **Tirer la taille de chaque bloc au hasard**
- Stratification : ajoutez le facteur **Site** avec les modalités **A, B, C**
- Gardez la graine proposée et l'option **Essai en aveugle**, puis **OK**.

Le panneau de gauche résume le plan : notez la **graine**, qui permet de reproduire la liste à l'identique.

## Interpréter

Avec une différence de 3 points et un écart type de 6 (effet d = 0,5), il faut analyser **64 participants par bras** ; avec 15 % d'abandons, il faut en recruter **152**. Diviser l'effet visé par deux multiplierait cet effectif par quatre.

Les **blocs permutés** garantissent que les bras restent de taille comparable tout au long du recrutement ; des **tailles de bloc variables** empêchent l'équipe de deviner le prochain bras ; la **stratification par site** répartit équitablement les participants de chaque site. Comme dans REDCap, la liste est générée une fois et reste cachée : c'est l'**allocation dissimulée**.

Gabarit APA (avec **vos** valeurs) :

> Pour détecter une différence de … points (écart type …) avec une puissance de … % (α = …), … participants par bras étaient nécessaires. La randomisation 1:1, en blocs permutés de taille … , stratifiée par …, a été générée par ordinateur ; l'allocation était dissimulée.

## Quiz

### Pourquoi la randomisation permet-elle d'attribuer la différence à l'intervention ?
- [ ] parce qu'elle rend les deux bras identiques à coup sûr
- [x] parce qu'elle répartit au hasard tous les facteurs qui influencent le résultat, même ceux qu'on ne mesure pas
- [ ] parce qu'elle augmente la taille de l'échantillon
> Le hasard ne garantit pas l'identité parfaite, mais les différences qui restent sont dues au hasard, ce que les tests statistiques prennent en compte.

### À quoi servent des blocs de taille variable ?
- [ ] à aller plus vite
- [x] à empêcher l'équipe de deviner le bras du prochain participant
- [ ] à augmenter la puissance
> Avec des blocs fixes de 4, on peut deviner le dernier bras de chaque bloc ; des tailles variables rendent la séquence imprévisible.

### Si l'on divise par deux la différence que l'on veut détecter, l'effectif nécessaire est…
- [ ] divisé par deux
- [ ] multiplié par deux
- [x] multiplié par environ quatre
> L'effectif varie comme l'inverse du carré de l'effet.
