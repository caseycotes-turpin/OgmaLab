---
id: A1-visite-interface
parcours: A
ordre: 1
titre: Visite guidée de l'interface
durée: 5 min
---

## Bienvenue dans OgmaLab

OgmaLab réunit dans **une seule fenêtre** tout ce qu'il faut pour analyser des données de recherche :

- des **documents** (entretiens, notes de terrain, articles en .docx, .pdf ou .txt) que vous codez ;
- des **médias** (vidéo, audio) que vous annotez et transcrivez ;
- des **données chiffrées** (questionnaires, mesures) que vous analysez statistiquement ;
- une **bibliographie** et un **journal de bord** (mémos).

Tout est enregistré dans un seul fichier de projet `.qntq`, sauvegardé automatiquement.

:::débutant
Pas d'inquiétude : chaque zone sera surlignée en **orange** quand on en parle. Vous pouvez cliquer partout, rien ne sera abîmé : vous travaillez sur un projet d'entraînement.
:::

:::avancé
Le fichier `.qntq` est une base SQLite autonome : il se copie, s'archive et se partage comme n'importe quel fichier, ce qui facilite la traçabilité (piste d'audit) et le partage avec un·e co-chercheur·se.
:::

## Étape : L'Explorateur de projet
cible: arbre

À gauche, juste à côté de la barre des espaces de travail, l'**Explorateur de projet** liste vos **documents** et les **thèmes** (codes) que vous créez.

- Un **double-clic** sur un document l'ouvre.
- Les thèmes s'organisent en hiérarchie (ex. `Stratégies/Sport`) : on peut les déplacer par glisser-déposer.

## Étape : Les espaces de travail
cible: onglets

Tout à gauche, la **barre des espaces de travail** regroupe les grandes tâches. Chaque espace a, en haut, sa propre rangée de **sous-onglets** :

- **🗂 Qualitatif** : *Texte* (lire et coder les documents), *Multimédia* (visionner, annoter et dessiner sur des vidéos), *Requêtes* et *Visualisations* (interroger et croiser vos codes) ;
- **📈 Quantitatif** : saisir, importer et analyser des données chiffrées ;
- **🧬 Biosignaux** : EEG, oculométrie, signaux physiologiques et une vue synchronisée qui les fait défiler ensemble avec une vidéo ;
- **🎲 Essais** : préparer et conduire la randomisation d'un essai clinique ;
- **📚 Bibliographie** : gérer vos références (APA, IEEE).

Vous n'utilisez pas tout ? **Affichage › Espaces de travail du projet** masque ceux dont ce projet n'a pas besoin (rien n'est effacé, et vous pouvez les réafficher à tout moment).

## Étape : Chercher un outil
cible: recherche

Le bouton **🔍 Chercher**, en haut de la barre (ou **Ctrl+P**), trouve n'importe quelle commande, page ou leçon : tapez « ICA », « khi-carré » ou « importer », puis **Entrée**. OgmaLab ouvre le bon espace et lance la commande.

Tous les raccourcis clavier (coder avec **Ctrl+1 … 9**, lecture avec **Espace**, changer d'espace avec **Ctrl+Maj+1 … 5**…) sont réunis dans **Aide › ⌨️ Raccourcis clavier** (**Ctrl+/**).

## Étape : Le journal de bord
cible: memos

À droite, le **Journal (Mémos)** sert à noter vos idées, vos décisions et vos doutes au fil de l'analyse. C'est un outil méthodologique essentiel : il garde la trace de votre raisonnement.

## Étape : Les données quantitatives
cible: onglet:quantitatives
vérifier: onglet quantitatives

Dans la barre de gauche, cliquez sur **📈 Quantitatif**. Vous y trouverez l'**affichage des données**, l'**affichage des variables**, les **résultats**, et les menus **Analyse** et **Graphiques**.

## Étape : Le Centre d'apprentissage et le tuteur
cible: tuteur

Vous êtes ici : le **Centre d'apprentissage** contient les leçons. En bas, le **tuteur** (un modèle d'IA local, Ollama) répond à vos questions en tenant compte de ce qui est affiché à l'écran.

Essayez par exemple : « Quelle est la différence entre une analyse qualitative et quantitative ? »

Le Centre d'apprentissage se rouvre à tout moment avec **F1** ou le menu **Aide**.

## Quiz

### Où sont enregistrées toutes les données d'un projet ?
- [ ] Dans un dossier par type de fichier
- [x] Dans un seul fichier .qntq
- [ ] Sur un serveur en ligne
> Le projet est un fichier unique, sauvegardé automatiquement, que vous pouvez copier ou archiver.

### À quoi sert le Journal (Mémos) ?
- [ ] À stocker les fichiers importés
- [x] À garder la trace de vos idées et décisions d'analyse
- [ ] À exporter la bibliographie
> Les mémos documentent votre raisonnement : ils soutiennent la rigueur et la réflexivité de l'analyse.
