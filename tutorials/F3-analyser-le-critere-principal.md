---
id: F3-analyser-le-critere-principal
parcours: F
ordre: 3
titre: Analyser le critère principal d'un essai
durée: 35 min
---

## Intention de traiter

L'essai SOMMEIL est terminé : 160 participants ont été randomisés (80 par bras). Avant toute comparaison, CONSORT demande de montrer le **flux des participants** et leurs **caractéristiques initiales**.

L'analyse principale se fait en **intention de traiter** (ITT) : chaque participant est analysé dans le bras où il a été randomisé, **qu'il ait suivi l'intervention ou non**. Retirer ceux qui ont abandonné l'application reviendrait à comparer des groupes qui ne sont plus randomisés (les plus motivés d'un côté).

Pour un critère continu mesuré au départ et à la fin, l'analyse recommandée est l'**ANCOVA** : on compare les scores finaux en ajustant sur le score initial.

:::débutant
L'ajustement sur le score initial ne « corrige » pas un biais : il retire de la variabilité due aux différences de départ entre personnes, ce qui rend l'estimation plus **précise** (intervalle plus étroit).
:::

:::avancé
Les données manquantes ne sont pas anodines : l'analyse en cas complets n'est sans biais que si elles manquent complètement au hasard. L'**imputation multiple** (équations chaînées, 20 jeux, combinés par les règles de Rubin) suppose seulement qu'elles manquent au hasard conditionnellement aux variables observées (MAR). Prévoyez-la au plan d'analyse, avec une analyse per protocole en sensibilité.
:::

## Étape : Choisir les données de l'essai
cible: quant_jeu
vérifier: jeu_actif SOMMEIL

Dans l'onglet **📈 Données quantitatives**, choisissez le jeu **Essai SOMMEIL – application TCC-I (entraînement, fictif)** dans la liste « Jeu de données ». Parcourez les variables : **bras**, **isi_initial**, **isi_12sem**, **remission**, **adhesion**.

## Étape : Le diagramme CONSORT
cible: quant_menus
vérifier: resultat "Essais cliniques – Diagramme CONSORT" isi_12sem

Menu **Analyse › Essais cliniques › Diagramme CONSORT…**

- Bras de randomisation : **bras** ; critère principal : **isi_12sem** ; adhésion : **adhesion**
- Personnes évaluées : **240** ; exclues : **80** ; motif : « ISI < 10 ou refus »
- **OK**

Combien de participants sont perdus de vue dans chaque bras ?

## Étape : Le tableau 1
cible: quant_menus
vérifier: resultat "Essais cliniques – Tableau 1 (caractéristiques initiales)" age

Menu **Analyse › Essais cliniques › Tableau 1 (caractéristiques initiales)…**

- Bras : **bras** ; caractéristiques : **site**, **sexe**, **age**, **isi_initial** ; **OK**.

Remarquez l'absence de valeurs p et lisez la colonne **Diff. standardisée**.

## Étape : L'analyse principale (ANCOVA)
cible: quant_menus
vérifier: resultat "Essais cliniques – Critère continu" isi_initial

Menu **Analyse › Essais cliniques › Critère continu (ANCOVA)…**

- Critère : **isi_12sem** ; bras : **bras** ; mesure initiale : **isi_initial** ; autres covariables : **site**
- Population : **Intention de traiter** ; données manquantes : **Cas complets** ; **OK**.

Comparez l'analyse **non ajustée** et l'analyse **ajustée** : laquelle a l'intervalle le plus étroit ?

## Étape : Tenir compte des données manquantes
cible: quant_menus
vérifier: resultat "Essais cliniques – Critère continu" Rubin

Relancez la même analyse en choisissant **Données manquantes : Imputation multiple (20 jeux)**. Tous les participants randomisés sont maintenant analysés : l'effet change-t-il beaucoup ?

## Étape : Le critère binaire
cible: quant_menus
vérifier: resultat "Essais cliniques – Critère binaire" remission

Menu **Analyse › Essais cliniques › Critère binaire (risques)…**

- Critère : **remission** ; bras : **bras** ; valeur de l'événement : **1** ; l'événement est **favorable** ; **OK**.

Lisez la différence de risques, le risque relatif et le **nombre de sujets à traiter**.

## Étape : Interpréter le résultat
cible: quant_resultats
vérifier: interpretation_ouverte

Cliquez sur **« 🔎 Interpréter ce résultat »** sous le dernier résultat.

## Interpréter

Le diagramme CONSORT montre 27 participants perdus de vue (12 et 15) : des pertes modérées et proches entre bras. Le tableau 1 confirme que la randomisation a produit des bras comparables. En intention de traiter, l'ISI à 12 semaines est plus faible d'environ **3,7 points** dans le bras TCC-I après ajustement ; l'ANCOVA réduit nettement l'erreur type par rapport à la comparaison non ajustée. L'imputation multiple donne un résultat très proche, ce qui rend la conclusion robuste aux données manquantes. Environ un participant sur trois est en rémission avec la TCC-I contre un sur sept avec les conseils : il faut traiter environ **5 personnes** pour une rémission de plus.

Gabarit APA (avec **vos** valeurs) :

> En intention de traiter, après ajustement sur le score initial et le site, le score ISI à 12 semaines était plus faible de … points dans le bras TCC-I (IC 95 % […], *p* …). La rémission concernait … % des participants du bras TCC-I et … % du bras contrôle (différence de risques … %, IC 95 % […] ; NST = …).

## Quiz

### Un participant du bras TCC-I n'a jamais ouvert l'application. En intention de traiter, il est…
- [ ] retiré de l'analyse
- [ ] analysé dans le bras contrôle
- [x] analysé dans le bras TCC-I
> On analyse selon la randomisation : c'est ce qui préserve la comparabilité des bras.

### Pourquoi n'y a-t-il pas de valeurs p dans le tableau 1 ?
- [x] parce qu'après une randomisation les différences initiales sont dues au hasard par définition
- [ ] parce que les effectifs sont trop petits
- [ ] parce que les variables sont catégorielles
> On juge l'ampleur des déséquilibres (différences standardisées), pas leur significativité.

### Un NST de 5 signifie…
- [ ] que 5 % des participants guérissent
- [x] qu'il faut traiter 5 personnes pour obtenir une rémission de plus qu'avec la référence
- [ ] que l'effet est 5 fois plus grand
> NST = 1 / différence de risques (1 / 0,19 ≈ 5).
