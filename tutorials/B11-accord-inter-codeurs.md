---
id: B11-accord-inter-codeurs
parcours: B
ordre: 11
titre: Coder à plusieurs et mesurer l'accord
durée: 25 min
---

## Pourquoi coder à plusieurs ?

Quand deux personnes codent le même entretien, leurs différences révèlent les définitions floues du livre de codes. L'**accord inter-codeurs** mesure à quel point elles appliquent les thèmes de la même façon.

Cette mesure ne convient pas à toutes les approches. Elle est courante en analyse de contenu ; en analyse thématique réflexive (Braun et Clarke), la subjectivité de la personne qui analyse est une ressource, et un score d'accord n'est pas recherché. Dans tous les cas, **discuter des désaccords** est utile.

## Les mesures

- Le **pourcentage d'accord** : la part des unités où les personnes ont pris la même décision. Simple, mais il monte tout seul quand un thème est rare.
- Le **kappa de Cohen** (deux personnes) ou **de Fleiss** (trois ou plus) : l'accord corrigé pour le hasard.
- L'**alpha de Krippendorff** : corrigé pour le hasard, utilisable avec plusieurs personnes et quand tout le monde n'a pas codé tous les documents.

1 signifie un accord parfait ; 0, un accord égal au hasard ; une valeur négative, un accord pire que le hasard.

:::débutant
Exemple : un thème n'apparaît que dans 2 paragraphes sur 100. Deux personnes qui ne se rejoignent jamais sur ce thème peuvent quand même afficher 96 % d'accord, car elles sont d'accord sur les 96 autres paragraphes. Le kappa, lui, sera proche de 0.
:::

:::avancé
Krippendorff (2004) recommande un alpha d'au moins 0,80, et d'au moins 0,667 pour des conclusions provisoires. Ces seuils sont des conventions. Le score dépend aussi de l'**unité** choisie (phrase, paragraphe, seconde) : indiquez-la toujours avec le résultat.
:::

## Étape : Ajouter une seconde personne
cible: arbre

1. Ouvrez **Codage › Ajouter une personne…** et donnez un nom fictif. Les nouveaux codages lui sont maintenant attribués ; le nom de la personne active est affiché en bas de la fenêtre.
2. Les codages de l'autre personne sont masqués : c'est le **codage en aveugle**. Les thèmes, eux, sont communs.

## Étape : Coder le même entretien
cible: editeur
vérifier: codes_nouveaux 2

Ouvrez un entretien déjà codé et codez au moins deux passages avec les thèmes existants, sans regarder les premiers codages.

## Étape : Comparer
cible: arbre

1. Ouvrez **Codage › 🤝 Accord inter-codeurs…**, cochez les personnes et les documents que **chacune a vraiment codés**, puis **« Calculer l'accord »**.
2. Dans **« Désaccords »**, double-cliquez sur une ligne pour ouvrir le passage.
3. **Codage › Afficher les codages de tout le monde** montre l'ensemble dans le texte.

## Travailler sur deux ordinateurs

**📤 Préparer une copie à coder…** crée un fichier avec les documents et les thèmes, sans vos codages. Envoyez-le à l'autre personne ; quand elle vous le rend, **📥 Importer les codages d'une copie…** les ajoute à votre projet sous son nom.

## Interpréter

Un score faible n'est pas un échec : il indique quel thème redéfinir. La démarche habituelle est de coder quelques documents, discuter des désaccords, préciser le livre de codes, puis coder de nouveaux documents et mesurer encore. Rapportez la mesure, l'unité, le nombre de personnes et la part du corpus codée en double. La section « Accord inter-codeurs » du rapport (**Fichier › 📄 Créer un rapport…**) les reprend.

## Quiz

### Deux personnes ont 97 % d'accord sur un thème rare, mais un kappa de 0,05. Que conclure ?
- [ ] L'accord est excellent
- [x] L'accord sur ce thème n'est guère meilleur que le hasard
- [ ] Le calcul du kappa est faux
> Le pourcentage est gonflé par les nombreuses unités où personne n'applique le thème.

### Pourquoi masquer les codages de l'autre personne ?
- [x] Pour que les décisions soient indépendantes
- [ ] Pour aller plus vite
- [ ] Pour éviter de créer des thèmes
> Si la seconde personne voit les premiers codages, l'accord mesuré n'a plus de sens.

### Que faut-il toujours indiquer avec le score ?
- [ ] La durée du codage
- [x] L'unité comparée et le nombre de personnes
- [ ] Le nom des personnes
> Le même codage donne des scores différents selon qu'on compare des phrases ou des paragraphes.
