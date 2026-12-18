---
id: C14-eeg
parcours: C
ordre: 14
titre: EEG – nettoyer le signal et mesurer une P300
durée: 30 min
---

## Ce que mesure l'EEG

L'électroencéphalogramme enregistre, à la surface du crâne, de très petites tensions (quelques microvolts) produites par l'activité de millions de neurones. Le projet d'entraînement contient un enregistrement **fictif** de 4 minutes : 32 électrodes placées selon le système **10-20**, un canal **EOG** (mouvements des yeux), et une tâche « oddball » où un stimulus **standard** (80 %) alterne avec un stimulus **cible** rare (20 %).

Les stimuli rares et attendus provoquent une onde positive vers 300 ms sur le sommet arrière de la tête : la **P300**. C'est elle que vous allez mesurer.

:::débutant
Le signal brut contient beaucoup de choses qui ne viennent pas du cerveau : des dérives lentes, le bruit du secteur électrique, les clignements des yeux (bien plus amples que l'EEG) et parfois une électrode mal posée. Le **prétraitement** retire tout cela avant toute mesure.
:::

:::avancé
Chaque étape est enregistrée dans une chaîne rejouée à partir du fichier d'origine, qui n'est jamais modifié : vous pouvez retirer la dernière étape à tout moment. L'ordre conseillé ici : canaux défectueux → filtres → ICA → interpolation → référence moyenne.
:::

## Étape : Ouvrir l'enregistrement
cible: onglet:EEG
vérifier: eeg_charge

Dans la barre de gauche, cliquez sur **🧬 Biosignaux**, puis sur le sous-onglet **🧠 EEG**, et choisissez **Oddball visuel (entraînement, fictif)** dans la liste « Enregistrement ». Décochez **Signal prétraité** pour voir le signal brut, faites défiler le temps avec la barre du bas et les canaux avec la molette.

Repérez les grands pics sur **Fp1**, **Fp2** et **EOG** : ce sont des clignements.

## Étape : Marquer le canal défectueux
cible: eeg_signal
vérifier: eeg_etape bads

Une électrode est beaucoup plus bruitée que les autres (menu **Analyse EEG › Informations sur l'enregistrement** la signale). Cliquez sur son nom à gauche du tracé : il passe en **rouge** et une étape « Canaux défectueux » apparaît à droite.

## Étape : Filtrer
cible: eeg_menus
vérifier: eeg_etape filter

Menu **Prétraitement › Filtrer (passe-bande)…** : **0,1** à **40** Hz, puis **Prétraitement › Filtre coupe-bande (secteur)…** à **50 Hz**. Recochez **Signal prétraité** : les dérives et le bruit rapide ont disparu.

## Étape : Corriger les clignements par ICA
cible: eeg_menus
vérifier: eeg_etape ica

Menu **Prétraitement › Analyse en composantes indépendantes (ICA)…** : 15 composantes, **EOG** comme canal de référence oculaire, puis **OK** (environ une minute).

Regardez les topographies dans « Résultats » : la composante proposée est concentrée à l'avant de la tête. Confirmez son retrait.

## Étape : Interpoler et re-référencer
cible: eeg_menus
vérifier: eeg_etape reref

Menu **Prétraitement › Interpoler les canaux défectueux**, puis **Prétraitement › Re-référencer…** : **Moyenne de toutes les électrodes**.

## Étape : Mesurer la P300
cible: eeg_menus
vérifier: resultat "EEG – Potentiels évoqués (ERP)" Pz

Menu **Analyse EEG › Potentiels évoqués (ERP)…**

- Conditions : **standard** et **cible** ; électrodes : **Pz** et **Fz**
- Époque de −0,2 à 0,8 s, ligne de base cochée, rejet à 100 µV
- Fenêtre de mesure : **0,25** à **0,50** s ; cochez **Envoyer les amplitudes… dans l'affichage des données**, puis **OK**.

## Étape : Interpréter
cible: quant_resultats
vérifier: interpretation_ouverte

Cliquez sur **« 🔎 Interpréter ce résultat »** sous l'ERP. Où l'écart entre cible et standard est-il le plus grand ? Combien d'essais ont été rejetés ?

## Interpréter

À **Pz**, la courbe des cibles monte nettement entre 250 et 500 ms alors que celle des standards reste proche de zéro, et la carte topographique montre un maximum centro-pariétal : c'est une **P300**. Sans la correction ICA, beaucoup d'essais seraient rejetés à cause des clignements.

Le test fourni compare les essais d'**un seul** participant. Dans une vraie étude, vous mesureriez l'amplitude moyenne de chaque participant et compareriez les conditions avec un test t apparié ou une ANOVA à mesures répétées (Analyse › Modèle linéaire général). Les amplitudes envoyées dans l'affichage des données servent à cela.

Gabarit APA (avec **vos** valeurs) :

> Le signal a été filtré entre 0,1 et 40 Hz, les artefacts oculaires corrigés par ICA et les données re-référencées à la moyenne. L'amplitude moyenne entre 250 et 500 ms à Pz était plus grande pour les cibles (*M* = … µV) que pour les standards (*M* = … µV), *t*(…) = …, *p* … .

## Quiz

### Pourquoi corriger les clignements par ICA plutôt que rejeter les essais ?
- [ ] parce que l'ICA augmente l'amplitude de la P300
- [x] pour garder les essais tout en retirant la composante oculaire
- [ ] parce que le rejet est interdit
> Avec beaucoup de clignements, le rejet ferait perdre une grande partie des essais.

### Une fenêtre de mesure de l'ERP doit être choisie…
- [x] à l'avance, d'après la littérature ou un plan préenregistré
- [ ] après avoir regardé où la différence est la plus grande
- [ ] au hasard
> Choisir la fenêtre d'après ses propres données gonfle le risque de faux positifs.

### Que montre une onde positive vers 300 ms à Pz, plus grande pour les stimuli rares ?
- [ ] un artefact musculaire
- [ ] le bruit du secteur
- [x] une P300, liée à la détection d'un événement rare et pertinent
> La P300 (P3b) est maximale sur les électrodes centro-pariétales.
