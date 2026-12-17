---
id: C11-plans-avances
parcours: C
ordre: 11
titre: ANCOVA, mesures répétées et modèle mixte
durée: 30 min
---

## Au-delà de l'ANOVA à un facteur

Dans l'enquête, chaque étudiant·e a été mesuré·e **trois fois** : avant le programme (stress_pre), juste après (stress_post) et trois mois plus tard (stress_suivi). La vraie question n'est donc pas « les groupes diffèrent-ils après ? », mais « **le stress a-t-il évolué différemment selon le programme ?** ». Trois outils y répondent :

- l'**ANCOVA** compare le stress après en **contrôlant** le stress avant (groupes mis « à égalité » au départ) ;
- l'**ANOVA à mesures répétées mixte** suit les trois mesures et teste l'**interaction temps × programme** ;
- le **modèle linéaire mixte** fait la même chose sur des données au format long et tolère les mesures manquantes.

:::débutant
Une **interaction** signifie que l'effet d'une variable dépend d'une autre : ici, que la baisse du stress n'est pas la même dans les trois programmes. Dans un plan avant/après avec groupe contrôle, c'est en général le résultat central.
:::

:::avancé
Sans randomisation, l'ANCOVA ajuste les différences initiales mais ne rend pas les groupes comparables sur d'autres variables non mesurées. Les sommes des carrés sont de type III, comme dans SPSS. En mesures répétées, la sphéricité (Mauchly) conditionne la lecture univariée : avec ε de Greenhouse-Geisser < 0,75, utilisez la correction ou les tests multivariés.
:::

## Étape : Une ANCOVA
cible: quant_menus
vérifier: resultat "Modèle linéaire général – univarié" stress_post stress_pre

Menu **Analyse › Modèle linéaire général › Univarié (ANOVA factorielle, ANCOVA)…**

- Variable dépendante : **stress_post**
- Facteurs fixes : **groupe**
- Covariables : **stress_pre**
- Gardez les moyennes marginales estimées et le tracé de profil, puis **OK**.

Regardez le tableau **Homogénéité des pentes** : l'interaction groupe × stress_pre doit être non significative pour que l'ANCOVA soit interprétable.

## Étape : L'ANOVA à mesures répétées mixte
cible: quant_menus
vérifier: resultat "ANOVA à mesures répétées" stress_suivi groupe

Menu **Analyse › Modèle linéaire général › Mesures répétées…**

- Niveaux du facteur intra-sujets, **dans l'ordre** : **stress_pre**, **stress_post**, **stress_suivi**
- Facteur inter-sujets : **groupe**
- Cochez **Effets simples dans chaque groupe**, puis **OK**.

Lisez d'abord le test de **Mauchly**, puis la ligne corrigée de l'interaction temps × programme.

## Étape : Passer au format long
cible: quant_menus
vérifier: variable_existe score

Menu **Données › Restructurer (format large → long)…**

- Variables mesurées à plusieurs reprises : **stress_pre**, **stress_post**, **stress_suivi** (dans cet ordre)
- Identifiant des sujets : **id** ; variables fixes à recopier : **groupe**
- Gardez les noms proposés (**score** et **temps**), puis **OK**.

Un nouveau jeu de données de 450 lignes s'ouvre (150 personnes × 3 mesures). Le jeu d'origine reste disponible dans la liste **Jeu de données**.

## Étape : Le modèle linéaire mixte
cible: quant_menus
vérifier: resultat "Modèle linéaire mixte" score

Dans le jeu au format long, menu **Analyse › Modèles mixtes › Linéaire…**

- Variable dépendante : **score** ; sujets : **id**
- Facteurs : **temps** et **groupe** ; estimation **REML**, interactions cochées, puis **OK**.

Comparez l'interaction avec celle de l'ANOVA mixte, et repérez la **corrélation intraclasse**.

## Étape : Interpréter
cible: quant_resultats
vérifier: interpretation_ouverte

Cliquez sur **« 🔎 Interpréter ce résultat »** sous l'ANOVA à mesures répétées ou sous le modèle mixte. Dans quel groupe le stress baisse-t-il le plus ? L'effet se maintient-il au suivi ?

## Interpréter

Les trois analyses racontent la même histoire : le stress baisse surtout dans le groupe **méditation**, un peu dans le groupe sport et presque pas dans le groupe contrôle. L'ANCOVA le montre à un seul moment, l'ANOVA mixte et le modèle mixte montrent **l'évolution complète**. Le modèle mixte devient indispensable dès qu'il manque des mesures : l'ANOVA à mesures répétées exclurait toutes les personnes incomplètes.

Gabarit APA (avec **vos** valeurs) :

> Une ANOVA mixte (correction de Greenhouse-Geisser) a montré une interaction temps × programme, *F*(…, …) = …, *p* …, η²p = … : le stress a baissé de … points dans le groupe méditation contre … dans le groupe contrôle.

## Quiz

### Pourquoi une ANCOVA avec stress_pre comme covariable ?
- [ ] pour augmenter le nombre de groupes
- [x] pour comparer les groupes à stress initial égal et réduire la variance d'erreur
- [ ] parce que stress_post n'est pas normal
> La covariable ajuste les différences de départ et rend souvent le test plus puissant.

### Le test de Mauchly est significatif. Que faire ?
- [ ] abandonner l'analyse
- [x] lire la ligne corrigée (Greenhouse-Geisser) ou les tests multivariés
- [ ] supprimer une des mesures
> La correction réduit les degrés de liberté pour compenser la violation de la sphéricité.

### Quel avantage principal du modèle linéaire mixte ?
- [ ] il ne demande aucune condition
- [ ] il utilise le format large
- [x] il garde toutes les mesures disponibles, même quand certaines manquent
> L'ANOVA à mesures répétées exclut toute personne à qui il manque une mesure.
