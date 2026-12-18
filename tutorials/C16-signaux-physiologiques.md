---
id: C16-signaux-physiologiques
parcours: C
ordre: 16
titre: Signaux physiologiques – la peau et le cœur réagissent-ils au stress ?
durée: 30 min
---

## Ce que mesurent ces capteurs

Le corps réagit aux émotions et à l'effort avant même qu'on en ait conscience. Trois signaux simples à enregistrer le montrent :

- **l'activité électrodermale (EDA)**, ou conductance de la peau : deux électrodes sur les doigts ou le poignet mesurent la sueur produite par les glandes de la peau ;
- **le cœur**, avec un ECG (électrodes sur le torse) ou un PPG (capteur optique d'une montre ou d'un bracelet) ;
- **la respiration**, avec une ceinture autour du thorax.

Le projet d'entraînement contient une séance **fictive** de 6 minutes : 2 minutes de **repos**, 3 minutes de **tâche** pendant lesquelles la personne voit 20 images (10 **neutres**, 10 **stressantes**), puis une minute de **récupération**.

Question de l'étude : les images stressantes provoquent-elles une réaction plus forte du corps que les images neutres ?

:::débutant
La sueur des mains et des doigts n'est pas d'abord liée à la chaleur : elle est commandée par le **système nerveux sympathique**, celui de l'éveil et de la mobilisation (« combat ou fuite »). Quand quelque chose nous surprend, nous inquiète ou nous intéresse, la peau conduit un peu mieux l'électricité pendant quelques secondes. Ce signal ne dit pas si l'émotion est **positive ou négative** : seulement que le corps s'est **activé**.
:::

:::avancé
Le fichier est un CSV (`time`, `EDA` en µS, `ECG`, `RESP`, `event`) à 128 Hz. Les mêmes analyses fonctionnent sur un export Empatica E4 (dossier ou .zip), Shimmer (Consensys), BIOPAC (export texte d'AcqKnowledge) ou un fichier BrainVision/EDF/BDF dont les canaux sont typés `gsr`, `ecg` ou `resp`. Le traitement repose sur NeuroKit2 (Makowski et al., 2021).
:::

## Tonique et phasique : les deux parties de l'EDA

Le signal EDA se décompose en deux parties :

- le **niveau tonique** (SCL, *skin conductance level*) : la ligne de fond, qui monte et descend lentement en quelques dizaines de secondes. Il reflète l'**éveil général** (fatigue, concentration, stress qui dure) ;
- les **réponses phasiques** (SCR, *skin conductance responses*) : de petites « bosses » rapides. Une réponse **commence 1 à 4 secondes après** l'événement qui l'a provoquée, monte en 1 à 3 secondes puis redescend lentement.

On mesure chaque réponse par son **amplitude** (en microsiemens, µS) : on ne la compte que si elle dépasse un seuil, souvent **0,01 µS**. Il existe aussi des réponses **spontanées**, sans événement : c'est pour cela qu'on ne regarde que celles qui démarrent dans la **fenêtre de latence**.

:::débutant
Pensez au niveau tonique comme au niveau de la mer et aux réponses phasiques comme aux vagues. Une marée haute (SCL élevé) n'empêche pas de compter les vagues.
:::

:::avancé
OgmaLab sépare les deux composantes par un filtre passe-haut à 0,05 Hz, puis détecte toutes les réponses et applique un seuil d'amplitude absolu (réglable dans Réglages › Signaux et détection). La **magnitude** moyenne compte 0 pour les essais sans réponse ; l'**amplitude** moyenne ne porte que sur les essais avec réponse (Boucsein, 2012 ; Dawson, Schell et Filion, 2017).
:::

## Le cœur et la respiration

À partir des battements détectés, on calcule la **fréquence cardiaque** (en battements par minute, bpm) et la **variabilité de la fréquence cardiaque** (VFC) : l'intervalle entre deux battements change sans arrêt, et ces petites variations sont **plus grandes au repos** qu'en situation de stress. Le **RMSSD** (en ms) est l'indice de VFC le plus simple : il baisse avec le stress ou l'effort mental.

Juste après un stimulus, le cœur peut **ralentir** un court instant (on oriente son attention) ou **accélérer** (menace, effort). La respiration, elle, change le rythme cardiaque : il accélère à l'inspiration et ralentit à l'expiration.

:::avancé
Le RMSSD et la puissance HF (0,15–0,4 Hz) reflètent surtout l'activité vagale. Le rapport LF/HF n'est **pas** une mesure fiable de « l'équilibre sympatho-vagal ». Les indices fréquentiels demandent au moins 2 minutes, 5 minutes étant la norme (Task Force, 1996 ; Laborde, Mosley et Thayer, 2017).
:::

## Étape : Ouvrir l'enregistrement
cible: onglet:Signaux physiologiques
vérifier: physio_charge

Dans la barre de gauche, cliquez sur **🧬 Biosignaux**, puis sur le sous-onglet **💓 Signaux physiologiques**, et choisissez **Images stressantes (entraînement, fictif)** dans la liste « Enregistrement ». Le signal est traité en quelques secondes : quatre courbes s'affichent (conductance, niveau tonique, fréquence cardiaque, respiration). Les petits points sur la conductance sont les réponses détectées ; les pointillés, les événements.

## Étape : Explorer le signal
cible: physio_evenements
vérifier: aucun

Dans la liste **Événements** à droite, double-cliquez sur une image **stressante** : la vue se place sur ce moment. Une à trois secondes après le pointillé, la conductance monte puis redescend, et la fréquence cardiaque accélère. Faites de même avec une image **neutre**. Ctrl + molette pour zoomer, **↔ Tout afficher** pour revenir.

## Étape : Contrôler la qualité
cible: physio_menus
vérifier: resultat "Signaux physiologiques – Vue d'ensemble"

Menu **Analyse physiologique › Vue d'ensemble et qualité du signal**. Dans « Résultats », regardez la figure : le signal ne doit être ni plat, ni coupé de sauts brusques. Notez le **niveau tonique moyen** et le nombre de **réponses par minute**.

:::débutant
Un niveau tonique entre 1 et 20 µS est courant. Des valeurs proches de zéro signalent souvent une électrode décollée ; des valeurs de plusieurs centaines indiquent que le capteur enregistre une **résistance** (kΩ) et non une conductance : changez l'unité dans Réglages › Signaux et détection.
:::

## Étape : Mesurer les réponses aux images
cible: physio_menus
vérifier: resultat "Signaux physiologiques – Réponses aux événements" stressante

Menu **Analyse physiologique › Réponses aux événements…**

- Événements : sélectionnez seulement **neutre** et **stressante** (cliquez sur les autres pour les désélectionner)
- Ligne de base **1 s**, durée **6 s**, fenêtre de latence **1 à 4 s**
- Cochez **Envoyer les mesures… dans l'affichage des données**, puis **OK**.

## Étape : Comparer les phases
cible: physio_menus
vérifier: resultat "Signaux physiologiques – Mesures par période"

Menu **Analyse physiologique › Mesures par période…** : découpage **Entre un marqueur et le suivant**, marqueurs **repos**, **tâche** et **récupération**, puis **OK**. Le niveau tonique et la fréquence cardiaque montent-ils pendant la tâche ? Redescendent-ils pendant la récupération ?

## Étape : Interpréter
cible: quant_resultats
vérifier: interpretation_ouverte

Cliquez sur **« 🔎 Interpréter ce résultat »** sous les réponses aux événements. Quelle part des images stressantes provoque une réponse électrodermale ? Et des images neutres ?

## Interpréter

Presque toutes les images **stressantes** provoquent une réponse électrodermale nette (environ 0,5 µS) et une accélération cardiaque de quelques battements par minute ; les images **neutres** en provoquent moins souvent, et de bien plus petites. Sur la séance, le niveau tonique et la fréquence cardiaque montent pendant la tâche et redescendent en partie à la récupération, tandis que le RMSSD baisse pendant la tâche.

Comme pour l'EEG, ces moyennes décrivent les essais d'**une seule** personne. Dans une vraie étude, calculez la magnitude moyenne par participant et par condition (les mesures envoyées dans l'affichage des données servent à cela), transformez-la souvent en log(1 + x), puis comparez les conditions avec un **test t apparié**.

Gabarit APA (avec **vos** valeurs) :

> La magnitude des réponses électrodermales était plus grande après les images stressantes (*M* = … µS) qu'après les images neutres (*M* = … µS), *t*(…) = …, *p* … .

## Éthique et précautions

- Ces signaux sont des **données de santé** dans la plupart des législations : consentement éclairé, stockage sécurisé, pseudonymisation. Vous restez responsable du respect des lois qui s'appliquent à votre étude.
- Ils ne permettent **pas** de lire une émotion précise ni de détecter un mensonge.
- Notez la température de la pièce, l'heure, la caféine et les médicaments : ils modifient l'EDA et le cœur.
- Laissez 5 à 10 minutes d'adaptation avant de mesurer une ligne de base, et contrebalancez l'ordre des conditions entre participants.

## Synchroniser avec une vidéo

Si vous avez filmé la séance, ajoutez la vidéo au projet puis, dans le sous-onglet Signaux physiologiques, **Réglages › Lier à une vidéo du projet…** : indiquez à quel moment de la vidéo l'enregistrement a commencé. Les courbes s'affichent alors **sous la ligne de temps de codage** de la vidéo, et vos annotations deviennent des événements (préfixe 🎬) pour l'analyse des réponses ou des périodes.

Pour voir **plusieurs enregistrements à la fois** (par exemple EEG, regard et conductance d'une même séance) avec la vidéo et ses codes, ouvrez le sous-onglet **🎛 Vue synchronisée** : choisissez la vidéo de référence, ajoutez les enregistrements, puis réglez le décalage de chacun (ou utilisez **⏱ Aligner sur un événement…**). Tout défile ensemble, et les événements de chaque source sont marqués sur toutes les courbes.

:::débutant
Pour retrouver facilement le décalage, demandez au participant de taper deux fois sur le capteur au début de la séance : le geste se voit sur la vidéo et fait un pic dans le signal.
:::

## Quiz

### Une réponse électrodermale à un stimulus commence en général…
- [ ] immédiatement, en moins de 0,2 s
- [x] 1 à 4 secondes après le stimulus
- [ ] 10 à 20 secondes après le stimulus
> La sudation dépend d'une commande nerveuse lente : on ne compte que les réponses qui débutent dans cette fenêtre de latence.

### Que reflète le niveau tonique (SCL) ?
- [x] l'éveil général, qui varie lentement
- [ ] la réponse à un stimulus précis
- [ ] la valence (positive ou négative) d'une émotion
> Les réponses phasiques (SCR) répondent aux événements ; le niveau tonique suit l'éveil de fond.

### Un RMSSD qui baisse pendant une tâche suggère…
- [ ] une meilleure récupération
- [x] davantage de stress ou d'effort mental
- [ ] une erreur de détection des battements, à coup sûr
> La variabilité battement à battement diminue quand l'activité parasympathique (vagale) baisse.

### Peut-on dire, avec l'EDA seule, qu'une image a provoqué de la peur ?
- [ ] oui, si la réponse est grande
- [x] non, l'EDA indique une activation, pas une émotion précise
- [ ] oui, si le cœur accélère aussi
> La surprise, l'intérêt ou l'effort produisent les mêmes réponses : il faut d'autres mesures (questionnaires, expressions) pour qualifier l'émotion.
