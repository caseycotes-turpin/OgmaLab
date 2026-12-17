---
id: C13-logistique-et-profils
parcours: C
ordre: 13
titre: Régression logistique et profils
durée: 25 min
---

## Prédire un oui ou un non

La variable **consultation** indique si l'étudiant·e a consulté un service d'aide psychologique (0 = non, 1 = oui). Une régression linéaire ne convient pas à une variable à deux modalités : la **régression logistique** prédit la **probabilité** de « oui » et exprime chaque effet par un **rapport de cotes** (Exp(B)).

- Exp(B) > 1 : le prédicteur augmente la probabilité de « oui » ;
- Exp(B) < 1 : il la diminue ;
- Exp(B) = 1 : pas d'effet.

:::débutant
La **cote** est le rapport « probabilité de oui / probabilité de non ». Un Exp(B) de 1,09 pour le stress veut dire que chaque point de stress en plus multiplie cette cote par 1,09, soit +9 %. Sur 10 points, l'effet se cumule : 1,09¹⁰ ≈ 2,4.
:::

:::avancé
Comptez environ 10 événements (modalité la moins fréquente) par prédicteur. Le test de Hosmer-Lemeshow doit être non significatif (bon ajustement). Pour une variable à plus de deux catégories : régression multinomiale ; pour des catégories ordonnées : régression ordinale (vérifiez l'hypothèse des droites parallèles).
:::

## Étape : La régression logistique binaire
cible: quant_menus
vérifier: resultat "Régression logistique binaire" consultation soutien

Menu **Analyse › Régression › Logistique binaire…**

- Variable dépendante : **consultation**
- Covariables : **stress_post**, **soutien**, **sexe** ; covariables catégorielles : **sexe**
- Gardez Hosmer-Lemeshow et les IC à 95 %, puis **OK**.

Lisez le **test omnibus**, le **R² de Nagelkerke**, le tableau de classement et les **Exp(B)**.

## Étape : Interpréter les rapports de cotes
cible: quant_resultats
vérifier: interpretation_ouverte

Cliquez sur **« 🔎 Interpréter ce résultat »**. Quels facteurs augmentent ou diminuent la probabilité de consulter ?

## Étape : Former des profils
cible: quant_menus
vérifier: resultat "Classification en k-moyennes" sommeil

La classification cherche des **groupes de personnes** qui se ressemblent, sans les connaître à l'avance.

Menu **Analyse › Classification › Nuées dynamiques (k-moyennes)…**

- Variables : **stress_post**, **sommeil**, **soutien**
- Nombre de classes : **3** ; standardisation cochée ; cochez **Comparer 2 à 8 classes**, puis **OK**.

Décrivez chaque classe à l'aide du tableau des centres en scores Z.

## Interpréter

Le stress augmente nettement la probabilité de consulter, le soutien social la diminue : les étudiant·es bien entouré·es cherchent moins d'aide professionnelle à stress égal. La classification fait apparaître des profils (par exemple « stress élevé et sommeil court ») qui peuvent guider une intervention ciblée ; elle reste descriptive et doit être validée avec d'autres variables.

Gabarit APA (avec **vos** valeurs) :

> Une régression logistique a prédit la consultation, χ²(…, *N* = …) = …, *p* …, *R*² de Nagelkerke = … . Le stress augmentait la probabilité de consulter (RC = …, IC 95 % […], *p* …) et le soutien social la diminuait (RC = …, IC 95 % […], *p* …).

## Quiz

### Exp(B) = 0,58 pour le soutien signifie…
- [ ] que 58 % des étudiant·es ont consulté
- [x] que chaque point de soutien en plus réduit la cote de consulter d'environ 42 %
- [ ] que le soutien n'a pas d'effet
> 1 − 0,58 = 0,42 : la cote diminue de 42 % par point.

### Quand préférer la régression ordinale à la logistique multinomiale ?
- [x] quand les catégories de la variable à prédire sont ordonnées
- [ ] quand il n'y a que deux catégories
- [ ] quand les prédicteurs sont catégoriels
> Elle exploite l'ordre et estime un seul effet par prédicteur.

### Dans les k-moyennes, pourquoi standardiser les variables ?
- [ ] pour obtenir plus de classes
- [x] pour que les variables aux grandes unités (stress sur 100) ne dominent pas les distances
- [ ] parce que c'est obligatoire pour la silhouette
> Sans standardisation, le stress (0-100) pèserait bien plus que le soutien (1-5).
