---
id: A3-enregistrer-et-exporter
parcours: A
ordre: 3
titre: Enregistrer, sauvegarder et exporter
durée: 8 min
---

## Votre travail est enregistré automatiquement

OgmaLab n'a pas de bouton « Enregistrer » : chaque code, mémo, annotation, modification de données ou résultat est écrit **immédiatement** dans le fichier de projet `.qntq`.

Ce qui reste à votre charge :

- **sauvegarder** : copiez régulièrement le fichier `.qntq` vers un autre support (disque externe, stockage institutionnel), OgmaLab fermé ;
- **versionner** : avant une étape importante (fusion de codes, recodage), gardez une copie datée, par exemple `projet_2026-12-17.qntq` ;
- **protéger** : stockez le projet dans un dossier chiffré ou sécurisé si les données sont sensibles.

:::débutant
Règle simple : trois copies, sur deux supports différents, dont une hors de votre ordinateur (règle « 3-2-1 »).
:::

:::avancé
Votre plan de gestion des données (PGD) précise souvent où et combien de temps conserver les données brutes, les données anonymisées et les fichiers d'analyse. Le fichier `.qntq` regroupe les trois : prévoyez une version anonymisée si vous devez déposer vos données dans un entrepôt.
:::

## Ce que l'on peut exporter

| Quoi | Où | Formats |
|---|---|---|
| Résultats statistiques | Données quantitatives › 📊 Résultats | Word (.docx), HTML |
| Jeu de données | Fichier de données › Exporter le jeu de données… | SPSS (.sav), Excel, CSV, texte |
| Bibliographie | espace 📚 Bibliographie | Word (.docx), APA 7e ou IEEE |

## Étape : Produire un résultat à exporter
cible: quant_menus
vérifier: resultat "Descriptives" stress_pre

Ouvrez **📈 Données quantitatives**, puis le menu **Analyse › Statistiques descriptives › Descriptives…**. Placez **stress_pre** et **stress_post** dans « Variables », puis **OK**.

## Étape : Exporter les résultats en Word
cible: quant_resultats

Dans **📊 Résultats**, cliquez sur **« 💾 Exporter en Word… »**. Sans sélection dans la liste de gauche, tous les résultats sont exportés ; sélectionnez-en un ou plusieurs pour n'exporter que ceux-là.

Les tableaux arrivent dans Word sous forme de vrais tableaux, faciles à mettre en forme selon les normes APA.

## Étape : Exporter le jeu de données
cible: quant_menus

Menu **Fichier de données › Exporter le jeu de données…** Le format **.sav** conserve les libellés, les étiquettes de valeurs et les valeurs manquantes : c'est le meilleur choix pour échanger avec d'autres logiciels de statistiques. Le **CSV** est le format le plus durable pour l'archivage, mais il perd les métadonnées.

Inutile d'exporter maintenant : retenez simplement où se trouve la commande.

## Étape : Exporter la bibliographie
cible: onglet:Bibliographie
vérifier: onglet Bibliographie

Dans la barre de gauche, ouvrez l'espace **📚 Bibliographie**. Le bouton **« 📄 Exporter en .docx »** produit la liste des références dans le style choisi (APA 7e ou IEEE).

## Quiz

### Quand le projet est-il enregistré ?
- [ ] Seulement quand on quitte OgmaLab
- [x] À chaque modification, automatiquement
- [ ] Toutes les dix minutes
> Chaque action est écrite immédiatement dans le fichier .qntq ; il reste à en faire des copies de sauvegarde.

### Quel format d'export conserve les étiquettes de valeurs et les valeurs manquantes ?
- [ ] CSV
- [x] SPSS (.sav)
- [ ] Texte tabulé
> Le .sav garde les métadonnées des variables ; le CSV ne contient que les valeurs.

### Avant de fusionner de nombreux codes, il est prudent de…
- [x] faire une copie datée du fichier .qntq
- [ ] supprimer les mémos
- [ ] exporter la bibliographie
> Une copie datée permet de revenir en arrière et documente l'évolution de l'analyse.
