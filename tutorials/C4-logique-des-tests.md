---
id: C4-logique-des-tests
parcours: C
ordre: 4
titre: La logique des tests statistiques
durée: 20 min
---

## De l'échantillon à la population

On étudie un **échantillon** (150 étudiant·es) pour tirer des conclusions sur une **population** (tous les étudiant·es comparables). Deux échantillons différents ne donneraient pas exactement les mêmes chiffres : c'est la **variabilité d'échantillonnage**. Un test statistique dit si l'écart observé dépasse ce que cette variabilité peut produire seule.

## Hypothèses, valeur p et seuil α

1. On formule une **hypothèse nulle** H₀ (aucun effet, aucune différence) et une **hypothèse alternative** H₁.
2. On calcule une statistique de test (t, F, χ²…) puis la **valeur p** : la probabilité d'obtenir un écart au moins aussi grand **si H₀ était vraie**.
3. Si *p* < α (souvent 0,05), on rejette H₀ ; sinon, on ne peut pas la rejeter.

:::débutant
« Ne pas rejeter H₀ » ne veut pas dire « prouver qu'il n'y a pas d'effet » : l'effet peut exister mais être trop petit pour être détecté avec cet échantillon.
:::

## Deux erreurs possibles

| | H₀ vraie dans la réalité | H₀ fausse dans la réalité |
|---|---|---|
| On rejette H₀ | **Erreur de type I** (faux positif), risque α | Bonne décision (puissance) |
| On ne rejette pas H₀ | Bonne décision | **Erreur de type II** (faux négatif), risque β |

La **puissance** (1 − β) est la probabilité de détecter un effet qui existe. Elle augmente avec la taille de l'effet et la taille de l'échantillon ; on vise souvent 0,80.

## Taille d'effet et intervalle de confiance

La valeur p dit si un effet est **détectable**, pas s'il est **important**. Avec 10 000 participant·es, une différence minuscule devient significative. On rapporte donc toujours :

- une **taille d'effet** (d de Cohen, r, η²), avec des repères conventionnels (Cohen, 1988) : d = 0,2 petit, 0,5 moyen, 0,8 grand ;
- un **intervalle de confiance** à 95 % : l'ensemble des valeurs plausibles de l'effet dans la population.

:::avancé
Un IC à 95 % qui ne contient pas la valeur nulle correspond à *p* < 0,05 en bilatéral. Pour planifier une étude, l'**analyse de puissance a priori** fixe la taille d'échantillon à partir de l'effet attendu (G*Power, ou le package pwr de R). Évitez les tests unilatéraux décidés après coup, le « p-hacking » (multiplier les analyses jusqu'à trouver p < 0,05) et le HARKing (formuler l'hypothèse après avoir vu les résultats) : le préenregistrement les prévient.
:::

## Étape : Tester une moyenne contre une norme
cible: quant_menus
vérifier: resultat "Test t pour échantillon unique" stress_post

Supposons qu'une étude nationale rapporte un stress moyen de **50** chez les étudiant·es. Notre échantillon est-il plus stressé ?

Menu **Analyse › Comparer les moyennes › Test t pour échantillon unique…** : **stress_post** dans « Variables à tester », valeur de test **50**, puis **OK**.

## Étape : Lire l'interprétation automatique
cible: quant_resultats
vérifier: interpretation_ouverte

Dans **📊 Résultats**, cliquez sur **« 🔎 Interpréter ce résultat »** sous le test. Repérez la valeur *p*, le *d* de Cohen et l'intervalle de confiance de la différence.

## Étape : Une hypothèse proche de la réalité
cible: quant_menus
vérifier: resultat "Test t pour échantillon unique" 57

Relancez le même test avec la valeur de test **57**, très proche de la moyenne observée. Comparez : la valeur *p* est maintenant grande et l'intervalle de confiance de la différence **contient 0**.

## Interpréter

Les deux tests utilisent les mêmes données ; seule l'hypothèse change. Avec 50, l'écart est grand, la valeur *p* très petite et l'effet grand. Avec 57, l'écart est minime : on ne peut pas conclure que la moyenne diffère de 57, ce qui ne prouve pas qu'elle vaut exactement 57.

## Quiz

### La valeur p est…
- [ ] la probabilité que H₀ soit vraie
- [x] la probabilité d'observer un écart au moins aussi grand si H₀ était vraie
- [ ] la taille de l'effet
> C'est une probabilité conditionnelle à H₀, pas une probabilité de H₀.

### Une erreur de type II consiste à…
- [ ] rejeter H₀ alors qu'elle est vraie
- [x] ne pas détecter un effet qui existe
- [ ] utiliser le mauvais test
> Le risque β diminue quand la puissance augmente.

### Avec un très grand échantillon, un résultat significatif…
- [ ] est forcément important en pratique
- [x] peut correspondre à un effet minuscule : il faut regarder la taille d'effet
- [ ] est forcément une erreur
> La signification dépend fortement de n ; la taille d'effet mesure l'importance.

### L'IC à 95 % de la différence contient 0. Que peut-on en déduire en bilatéral ?
- [x] p > 0,05 : la différence n'est pas significative au seuil de 5 %
- [ ] p < 0,05
- [ ] L'effet est grand
> IC et test bilatéral au seuil de 5 % donnent la même conclusion.
