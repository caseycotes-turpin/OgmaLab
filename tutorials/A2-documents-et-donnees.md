---
id: A2-documents-et-donnees
parcours: A
ordre: 2
titre: Ouvrir des documents et des données
durée: 7 min
---

## Ce que l'on peut importer

| Type | Formats | Où ? |
|---|---|---|
| Textes | .docx, .pdf, .txt | Fichier › Importer des documents (Ctrl+I) |
| Médias | .mp4, .avi, .mov, .mp3, .wav, .m4a, .aac | idem |
| Données chiffrées | .csv, .xlsx, .sav (SPSS) | espace 📈 Quantitatif › Importer |

:::débutant
Un **document** est un texte que vous lirez et coderez (par exemple la transcription d'un entretien). Un **jeu de données** est un tableau : une ligne par participant·e, une colonne par variable (âge, score…).
:::

## Éthique : avant d'importer

Avant d'importer des données de participant·es :

- **anonymisez** les noms, lieux et détails identifiants (pseudonymes) ;
- vérifiez que l'usage est couvert par le **consentement** et votre certificat éthique ;
- gardez le fichier `.qntq` dans un dossier **sécurisé** et faites des copies de sauvegarde.

:::avancé
Le traitement par l'IA (Ollama) se fait **localement** : aucune donnée ne quitte l'ordinateur, ce qui est compatible avec la plupart des exigences des comités d'éthique. Précisez-le dans votre section « Méthode » si vous utilisez l'auto-codage IA.
:::

## Étape : Ouvrir un entretien
cible: arbre
vérifier: document_ouvert

Dans l'**Explorateur de projet**, double-cliquez sur **« Entretien 01 – Camille »**. Le texte s'affiche dans le sous-onglet **Texte** de l'espace **🗂 Qualitatif**.

## Étape : Importer vos propres documents
cible: bouton_importer

Ce bouton (ou **Ctrl+I**) importe vos propres fichiers. Pour un PDF scientifique, OgmaLab tente aussi de retrouver la référence bibliographique à partir du DOI.

Inutile de le faire maintenant : les documents d'entraînement sont déjà là.

## Étape : Le jeu de données d'entraînement
cible: onglet:quantitatives
vérifier: jeu_charge

Dans la barre de gauche, ouvrez l'espace **📈 Quantitatif**. Le jeu « Enquête stress étudiant » contient 150 participant·es : programme suivi (contrôle, méditation, sport), stress avant et après, sommeil, soutien social, satisfaction.

## Étape : Importer un fichier de données
cible: quant_jeu

La liste **Jeu de données** permet de passer d'un tableau à l'autre ; **Importer…** ajoute un fichier CSV, Excel ou SPSS (.sav, avec ses étiquettes de valeurs et valeurs manquantes).

Vous pouvez aussi **coller** un tableau copié depuis Excel directement dans l'affichage des données (Ctrl+V).

## Quiz

### Que faut-il faire AVANT d'importer des entretiens réels ?
- [ ] Les convertir en PDF
- [x] Les anonymiser et vérifier le consentement
- [ ] Les traduire en anglais
> L'anonymisation et le respect du consentement sont des obligations éthiques de base.

### Dans un jeu de données, que représente généralement une ligne ?
- [x] Un·e participant·e (une observation)
- [ ] Une variable
- [ ] Une question du questionnaire
> Une ligne = une observation (souvent une personne) ; une colonne = une variable.
