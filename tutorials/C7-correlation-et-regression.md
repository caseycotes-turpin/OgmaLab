---
id: C7-correlation-et-regression
parcours: C
ordre: 7
titre: Corrélation et régression linéaire
durée: 25 min
---

## La corrélation

Le coefficient de corrélation mesure l'**intensité** et le **sens** de la relation entre deux variables, de −1 à +1 :

- positif : les deux variables augmentent ensemble ;
- négatif : quand l'une augmente, l'autre diminue ;
- proche de 0 : pas de relation **linéaire** (il peut exister une relation courbe).

Repères de Cohen pour |r| : 0,10 faible ; 0,30 modérée ; 0,50 forte. **Pearson** suppose deux variables d'échelle et une relation linéaire ; **Spearman** travaille sur les rangs (variables ordinales, relations monotones, valeurs extrêmes).

:::débutant
Corrélation n'est pas causalité : le sommeil et le stress peuvent être liés parce que le stress perturbe le sommeil, parce que le manque de sommeil augmente le stress, ou parce qu'un troisième facteur (la charge de travail) agit sur les deux.
:::

## La régression linéaire

La régression **prédit** une variable dépendante (VD) à partir d'un ou plusieurs prédicteurs. Elle estime :

- **R²** : la part de la variance de la VD expliquée par le modèle ;
- pour chaque prédicteur, **B** : de combien la VD change quand le prédicteur augmente d'une unité, **les autres prédicteurs étant constants** ;
- **β** (bêta) : le même effet en écarts types, pour comparer les prédicteurs entre eux.

:::avancé
Conditions : linéarité, indépendance des résidus (Durbin-Watson proche de 2), normalité et homoscédasticité des résidus (graphiques), absence de colinéarité forte (VIF < 5), pas d'observation trop influente (distance de Cook). Avec des groupes non randomisés, une régression qui contrôle le stress initial (ici stress_pre) est une façon d'approcher l'effet propre d'une variable, sans permettre de conclusion causale.
:::

## Étape : Regarder avant de calculer
cible: quant_menus
vérifier: resultat "Graphique"

Menu **Graphiques › Générateur de graphiques…** : type **Nuage de points**, **sommeil** en « Axe X », **stress_post** en « Axe Y », droite d'ajustement cochée.

La relation est-elle à peu près linéaire ? Y a-t-il des points isolés ?

## Étape : Les corrélations
cible: quant_menus
vérifier: resultat "Corrélations" sommeil

Menu **Analyse › Corrélation › Bivariée…** : **stress_pre**, **stress_post**, **sommeil** et **soutien** dans « Variables », Pearson coché, puis **OK**.

La matrice est symétrique : lisez seulement la moitié au-dessus de la diagonale.

## Étape : Une régression multiple
cible: quant_menus
vérifier: resultat "Régression linéaire" sommeil

Menu **Analyse › Régression › Linéaire…**

- Variable dépendante : **stress_post**
- Variables indépendantes : **stress_pre**, **sommeil**, **soutien**
- Méthode : **Entrée** ; gardez colinéarité et Durbin-Watson ; cochez les graphiques **Histogramme des résidus** et **ZRESID × ZPRED**.

## Étape : Interpréter le modèle
cible: quant_resultats
vérifier: interpretation_ouverte

Cliquez sur **« 🔎 Interpréter ce résultat »** sous la régression. Repérez R², les prédicteurs significatifs et leur sens, puis les éventuels avertissements (colinéarité, observations influentes).

## Interpréter

Comparez la corrélation simple entre sommeil et stress avec le β du sommeil dans la régression : il est plus faible, car une partie de la relation passe par le stress initial. C'est l'intérêt de la régression multiple : estimer la contribution **propre** de chaque prédicteur.

Gabarit APA (avec **vos** valeurs) :

> Le modèle expliquait … % de la variance du stress, *F*(…, …) = …, *p* … . Le sommeil prédisait un stress plus faible (β = …, *p* …), au-delà du stress initial.

## Quiz

### r = −0,48 entre sommeil et stress signifie…
- [x] une relation modérée : plus de sommeil va avec moins de stress
- [ ] que le sommeil cause une baisse du stress
- [ ] une relation nulle
> Le signe donne le sens ; |r| ≈ 0,5 est une relation modérée à forte. La causalité ne peut pas être établie.

### Dans une régression multiple, B d'un prédicteur indique…
- [ ] la corrélation simple avec la VD
- [x] le changement moyen de la VD pour +1 unité du prédicteur, les autres étant constants
- [ ] la part de variance expliquée
> C'est un effet partiel, « toutes choses égales par ailleurs ».

### Un VIF de 12 signale…
- [ ] un excellent modèle
- [x] une forte colinéarité entre prédicteurs
- [ ] des résidus normaux
> Les coefficients deviennent instables ; on retire ou combine des prédicteurs.
