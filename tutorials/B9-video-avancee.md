---
id: B9-video-avancee
parcours: B
ordre: 9
titre: Vidéo avancée : suivi automatique et multi-caméras
durée: 15 min
---

## Quand la vidéo devient une donnée

Filmer une séance (classe, consultation, jeu d'enfants, réunion) produit des données riches : gestes, déplacements, regards, prises de parole. OgmaLab propose quatre outils pour les analyser :

- la **ligne de temps de codage** (leçon B7) : chaque thème sur sa rangée, des instants et des intervalles ;
- le **verbatim synchronisé** (leçon B7) : la transcription défile avec la vidéo ;
- le **suivi automatique** d'un objet ou d'une personne ;
- la **lecture multi-caméras** synchronisée.

Les deux derniers fonctionnent **hors ligne** : aucune image ne quitte votre ordinateur.

:::débutant
Cette leçon se lit : il vous faut vos propres vidéos pour essayer. Les menus se trouvent dans **Vidéo** (barre de menus) et sous le lecteur du sous-onglet **🎬 Multimédia** (espace 🗂 Qualitatif).
:::

## Suivre un objet ou une personne

1. Ouvrez une vidéo, placez la lecture au moment où l'objet est bien visible.
2. Cliquez sur **« 🎯 Suivre un objet »**, puis **encadrez** l'objet sur l'image (cliquer-glisser).
3. Donnez un nom à la piste, choisissez la méthode et l'instant de fin, puis validez.

**Méthodes** : **CSRT** est plus précis et supporte mieux les changements de taille ; **KCF** est plus rapide. Un **cadre serré** autour d'un objet contrasté donne les meilleurs résultats.

Pendant la lecture, un cadre de couleur suit l'objet, avec une traînée des deux dernières secondes. La piste apparaît aussi sur la ligne de temps et dans la liste sous le lecteur ; un clic droit propose de l'**exporter en CSV** ou de l'**envoyer vers les données quantitatives** (temps, position, vitesse, distance cumulée).

## Limites du suivi

Un traqueur suit des **pixels**, pas une personne : il peut se perdre lors d'une **occlusion** (quelqu'un passe devant), d'un changement brusque d'éclairage, d'un mouvement très rapide ou d'une sortie du champ. OgmaLab indique le **pourcentage d'images** où l'objet a été retrouvé : en dessous de 80 %, vérifiez la piste à l'œil ou relancez le suivi après la perte.

Les positions sont en **pixels de l'image** : une distance en pixels n'est pas une distance en mètres. Pour comparer des séances, gardez la caméra fixe et au même endroit, ou calibrez (mesurez un objet de taille connue).

:::avancé
Avant d'analyser les vitesses, regardez la colonne « detecte » : les lignes à 0 sont des pertes, pas des arrêts. Un lissage léger (moyenne glissante sur 5 images) réduit le tremblement du cadre ; il ne corrige pas une erreur de suivi.
:::

## Plusieurs caméras, une seule horloge

Avec deux à quatre caméras (vue d'ensemble + gros plan, par exemple), les enregistrements ne démarrent jamais au même instant. **Vidéo › Multi-caméras synchronisées…** :

1. **➕ Nouveau groupe** : cochez les vidéos ; la première est la **référence** (son et annotations).
2. **🔊 Aligner par le son** : OgmaLab compare le son des caméras et calcule le **décalage** de chacune. La colonne « Fiabilité » signale un alignement douteux (en dessous de 1,5).
3. Lisez : une seule commande pilote toutes les caméras, recalées en continu.
4. **🔖 Annoter ce moment** crée une annotation sur la vidéo de référence, au temps de référence : elle apparaît sur sa ligne de temps.

:::débutant
Astuce de tournage : **un clap** (ou un frappé de mains) au début de l'enregistrement, bien audible par toutes les caméras, rend l'alignement par le son très fiable.
:::

Si une caméra n'a pas de son, réglez son décalage **à la main** (en millisecondes) en repérant un même événement sur les deux images.

## Éthique de l'analyse vidéo

Le suivi automatique et la multiplication des points de vue augmentent la quantité d'information sur les personnes filmées. Vérifiez que le **consentement** couvre ces analyses, conservez les vidéos sur un support sécurisé, et ne publiez que des images floutées ou des données agrégées.

## Quiz

### Le suivi indique que l'objet a été retrouvé sur 62 % des images. Que faire ?
- [ ] utiliser les vitesses telles quelles
- [x] vérifier la piste à l'œil et relancer le suivi après les pertes (cadre plus serré, méthode CSRT)
- [ ] passer à la méthode KCF, plus rapide
> En dessous de 80 %, les pertes sont nombreuses : les vitesses et distances calculées seraient trompeuses.

### Pourquoi faire un clap au début d'un tournage à plusieurs caméras ?
- [ ] pour réveiller les participants
- [x] pour créer un son net, commun à toutes les caméras, qui rend l'alignement par le son fiable
- [ ] pour que Whisper reconnaisse le début de la séance
> L'alignement cherche le décalage qui fait coïncider les sons des caméras : un événement sonore bref et fort est idéal.

### Une distance de 400 px parcourue par un enfant dans deux vidéos différentes est-elle comparable ?
- [ ] oui, toujours
- [x] seulement si la caméra est au même endroit avec le même cadrage (ou après calibration)
- [ ] non, jamais
> Les pixels dépendent de la distance à la caméra, du zoom et de la résolution.
