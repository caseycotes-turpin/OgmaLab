---
id: B7-video-et-audio
parcours: B
ordre: 7
titre: Analyser l'audio et la vidéo
durée: 15 min
---

## Les médias comme données

Un enregistrement garde ce que la transcription perd : le ton, les hésitations, les silences, les gestes, l'interaction. Deux façons de travailler, souvent combinées :

- **annoter directement le média** : on place des notes codées à des moments précis (horodatage) ;
- **transcrire** puis coder le texte comme un entretien écrit.

Dans OgmaLab, la transcription utilise **Whisper**, un modèle de reconnaissance vocale qui fonctionne **sur votre ordinateur** : l'enregistrement n'est envoyé nulle part.

:::débutant
Une transcription automatique n'est jamais parfaite : noms propres, mots techniques, voix superposées. Relisez-la toujours en réécoutant l'enregistrement.
:::

:::avancé
Choisissez et décrivez vos **conventions de transcription** : verbatim intégral (hésitations, rires, pauses chronométrées) pour une analyse conversationnelle, ou verbatim « nettoyé » pour une analyse thématique. La transcription est déjà une interprétation : documentez vos choix dans un mémo méthodologique.
:::

## Éthique

La voix et le visage sont des données **identifiantes**. Vérifiez que le consentement couvre l'enregistrement et son analyse, conservez les fichiers dans un espace sécurisé et n'utilisez que des extraits anonymisés (transcrits) dans vos publications.

## Étape : Ouvrir l'enregistrement
cible: arbre
vérifier: media_ouvert

Dans l'Explorateur, double-cliquez sur **« Témoignage audio – Léa (fictif).wav »**. L'onglet **🎬 Multimédia** s'ouvre. Cliquez sur **▶️** pour écouter (environ une minute ; le témoignage est fictif et lu par une voix de synthèse).

## Étape : Annoter un moment
cible: media
vérifier: codes_nouveaux 1

Quand Léa parle de la course à pied, mettez en pause et cliquez sur **« 🔖 Annoter ce moment »**. Choisissez ou tapez le thème `Stratégies d'adaptation/Sport`, ajoutez une courte note (« course le long du canal, tête plus claire ») et validez.

L'annotation est horodatée et rattachée au thème, comme un passage de texte codé.

## Étape : Retrouver une annotation
cible: notes_media

La liste sous le lecteur regroupe les annotations. **Double-cliquez** sur une annotation : la lecture se place au bon moment. Dans l'Explorateur, le thème contient désormais aussi cet extrait audio.

:::avancé
Sur une **vidéo**, le bouton **« 🖍️ Dessin »** permet d'entourer une zone de l'image (un geste, un objet) : le dessin est enregistré avec l'annotation et réaffiché au même instant.
:::

## Étape : Transcrire avec Whisper
cible: arbre
vérifier: document_nom Verbatim

Dans l'Explorateur, faites un **clic droit** sur le témoignage audio puis **« 📝 Générer Verbatim »**. La transcription tourne en arrière-plan (une à quelques minutes la première fois, le temps de charger le modèle). Un nouveau document **« Verbatim – … »** apparaît ensuite.

Si Ollama est lancé, il ajoute les noms des locuteurs. Si la transcription ne démarre pas sur votre ordinateur, cliquez sur **Passer**.

## Étape : Relire et coder la transcription
cible: editeur

Ouvrez le verbatim et comparez-le à l'audio : repérez les erreurs éventuelles. Codez ensuite un passage, par exemple les colocataires : `Soutien social/Pairs`.

## Quiz

### Que conserve l'enregistrement que la transcription perd souvent ?
- [ ] Le nombre de mots
- [x] Le ton, les pauses, les hésitations et l'interaction
- [ ] Le nom du fichier
> L'annotation directe du média permet d'analyser ces dimensions.

### Où s'exécute la transcription Whisper dans OgmaLab ?
- [x] Sur votre ordinateur
- [ ] Sur un serveur en ligne
- [ ] Dans Word
> Les données restent locales, ce qui facilite le respect de l'éthique.

### Une transcription automatique doit être…
- [ ] utilisée telle quelle
- [x] relue en réécoutant l'enregistrement
- [ ] supprimée après le codage
> Les erreurs de reconnaissance peuvent changer le sens d'un passage.
