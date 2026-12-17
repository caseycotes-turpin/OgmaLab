---
id: E1-gerer-ses-references
parcours: E
ordre: 1
titre: Gérer ses références
durée: 12 min
---

## Pourquoi un gestionnaire de références ?

Chaque idée empruntée doit être citée, et chaque citation doit renvoyer à une référence complète et correctement formatée. Gérer les références dans le projet évite les oublis, les erreurs de format et la recherche de dernière minute.

Dans OgmaLab, une référence est rattachée à un document du projet (un article PDF, une fiche de lecture). Quand vous importez un **PDF** qui contient un **DOI** (Digital Object Identifier), OgmaLab interroge la base **Crossref** pour remplir automatiquement auteurs, année, titre et revue.

:::débutant
Le DOI est l'identifiant permanent d'un article, par exemple `10.1191/1478088706qp063oa`. Il figure en général sur la première page du PDF.
:::

:::avancé
OgmaLab lance aussi un petit serveur local (`http://127.0.0.1:8000/api/bibliography`) qui expose vos références à d'autres outils de votre ordinateur, par exemple un module de traitement de texte. Rien n'est envoyé sur Internet, sauf la requête Crossref au moment de l'import d'un PDF.
:::

## APA 7e et IEEE

| | APA 7e | IEEE |
|---|---|---|
| Dans le texte | (Braun et Clarke, 2006) | [1] |
| Liste | ordre alphabétique des auteurs | ordre d'apparition, numérotée |
| Disciplines | psychologie, éducation, sciences sociales et de la santé | génie, informatique |

## Étape : Ouvrir la bibliographie
cible: onglet:Bibliographie
vérifier: onglet Bibliographie

Ouvrez l'onglet **📚 Bibliographie**. Le projet d'entraînement contient quatre fiches de lecture avec leur référence. L'aperçu sous le tableau montre la liste formatée.

## Étape : Compléter une référence
cible: bibliographie
vérifier: references_completes

La référence de **Lincoln et Guba** n'a pas d'année (elle apparaît « s.d. », sans date). Double-cliquez sur sa case **Année**, saisissez `1985` et appuyez sur Entrée. L'aperçu se met à jour.

Vérifiez toujours les références importées automatiquement : majuscules, accents, numéro d'édition.

## Étape : Changer de style
cible: bibliographie
vérifier: style_biblio IEEE

Sous le tableau, choisissez le style **IEEE** dans la liste **Style** et observez la différence avec APA (numérotation, ordre des éléments). Revenez ensuite à **APA 7e** si c'est le style de votre discipline.

## Étape : Exporter la liste
cible: bibliographie

Le bouton **« 📄 Exporter en .docx »** produit la liste des références, prête à coller à la fin de votre texte. Les titres de revues et d'ouvrages restent en italique.

## Quiz

### À quoi sert le DOI lors de l'import d'un article ?
- [ ] À traduire l'article
- [x] À retrouver automatiquement ses métadonnées (auteurs, année, titre, revue)
- [ ] À compter les citations
> OgmaLab interroge Crossref à partir du DOI.

### Dans le style IEEE, les références sont classées…
- [ ] par ordre alphabétique
- [x] par ordre d'apparition dans le texte, numérotées
- [ ] par année
> APA classe par auteurs ; IEEE numérote dans l'ordre des citations.

### Une référence importée automatiquement doit être…
- [ ] utilisée sans vérification
- [x] relue et corrigée si nécessaire
- [ ] supprimée
> Les métadonnées en ligne contiennent parfois des erreurs ou des oublis.
