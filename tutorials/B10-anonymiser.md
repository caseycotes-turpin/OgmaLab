---
id: B10-anonymiser
parcours: B
ordre: 10
titre: Anonymiser un projet
durée: 20 min
---

## Anonymiser, dépersonnaliser

Avant de partager des données (avec une collègue, un comité, une archive ouverte), il faut retirer ce qui permet de reconnaître les personnes. On distingue :

- les **identifiants directs** : nom, adresse, téléphone, courriel, visage, voix ;
- les **identifiants indirects** : des détails qui, réunis, désignent quelqu'un (« la seule sage-femme du village », une date, un accident rapporté dans le journal).

Remplacer « Camille » par « [Personne 1] » en gardant une clé de correspondance est une **pseudonymisation** : tant que la clé existe, les données peuvent être reliées à la personne et restent des renseignements personnels. Votre comité d'éthique et la loi qui s'applique à votre étude précisent ce qui est exigé.

:::débutant
Retenez l'essentiel : un nom remplacé ne suffit pas. Relisez toujours le texte en vous demandant « quelqu'un qui connaît cette personne la reconnaîtrait-il ? ».
:::

## Ce que fait OgmaLab

**Fichier › 🕶 Anonymiser le projet (copie)…** crée un **nouveau fichier de projet**. Votre projet n'est jamais modifié. Tout se passe sur votre ordinateur, sans internet.

La copie contient les documents, les transcriptions, les codages, les annotations et les mémos, avec les pseudonymes. Les codages restent sur les mêmes passages. Les liens vers les vidéos et les sons sont retirés. Les données quantitatives, les biosignaux, les essais et la bibliographie n'y sont que si vous les cochez, et ils ne sont **pas vérifiés**.

:::avancé
Le repérage utilise des modèles de langue (spaCy) pour les personnes, les lieux et les organisations, et des règles pour les dates, les courriels et les téléphones. Sur des textes de référence, ces modèles retrouvent environ quatre à cinq noms sur six ; un entretien oral, avec ses surnoms et ses fautes de transcription, est plus difficile. C'est pourquoi la relecture n'est pas facultative.
:::

## Étape : Ouvrir un entretien
cible: arbre
vérifier: document_ouvert

Ouvrez un entretien du projet d'entraînement et notez deux ou trois éléments qui pourraient identifier la personne, directement ou indirectement.

## Étape : Repérer et relire
cible: editeur

1. Ouvrez **Fichier › 🕶 Anonymiser le projet (copie)…**, puis cliquez sur **« 🔍 Repérer les noms, lieux, dates et coordonnées »**.
2. Parcourez la liste. Décochez ce qui n'identifie personne (un auteur cité, par exemple) et modifiez les pseudonymes si vous le souhaitez.
3. Dans **« Relecture »**, lisez chaque document. Sélectionnez un nom oublié, puis **« ➕ Remplacer partout le texte sélectionné »**.
4. Un prénom qui est aussi un mot courant (« Pierre ») ? Cochez **« Casse exacte »**, ou décochez une occurrence précise dans **« Occurrences »**.

## Étape : Créer la copie et la clé
cible: editeur

Cliquez sur **« Créer la copie anonymisée… »**. OgmaLab demande un **mot de passe** pour la clé. Rangez la clé ailleurs que la copie, et ne les envoyez jamais ensemble. Un mot de passe oublié ne peut pas être retrouvé.

Ouvrez ensuite la copie et relisez-la une dernière fois avant de la partager.

## Les visages et les voix

**Vidéo › 😶 Flouter les visages…** repère les visages et crée une **nouvelle vidéo** floutée. Regardez-la en entier : un visage de profil, dans l'ombre ou très petit peut être oublié. Pour ajouter une zone, tracez un cadre sur l'image, puis choisissez de suivre le mouvement ou non.

Le son est retiré, sauf si vous demandez de le garder. OgmaLab ne déguise pas les voix : une voix peut suffire à reconnaître quelqu'un. Dans la copie anonymisée, ouvrez la vidéo et indiquez le fichier flouté : les annotations gardent leur minutage.

## Interpréter

Un bon travail d'anonymisation est un **équilibre** : retirer assez pour protéger, garder assez pour que les données aient du sens. Notez vos décisions (ce qui a été remplacé, pourquoi, par qui) dans un mémo : elles font partie de votre méthode.

## Quiz

### Un entretien où tous les noms sont remplacés est-il forcément anonyme ?
- [ ] Oui, le nom est le seul élément identifiant
- [x] Non, des détails indirects peuvent encore désigner la personne
- [ ] Oui, si la clé est protégée par un mot de passe
> Un métier rare, un lieu et une date réunis suffisent parfois. La protection de la clé ne change rien au contenu du texte.

### Où garder la clé d'anonymisation ?
- [ ] Dans le même dossier que la copie anonymisée
- [x] Dans un endroit sécurisé, séparé de la copie
- [ ] Dans le courriel qui accompagne la copie
> Réunir la clé et la copie revient à partager les noms.

### Le repérage automatique n'a rien trouvé dans un document. Que faire ?
- [ ] Le partager tel quel
- [x] Le relire quand même
- [ ] Relancer le repérage jusqu'à ce qu'il trouve
> Le repérage oublie des noms. La relecture humaine est la véritable vérification.
