---
id: C15-oculometrie
parcours: C
ordre: 15
titre: Oculométrie – où regarde-t-on une publicité ?
durée: 25 min
---

## Ce que mesure un oculomètre

Un oculomètre (eye-tracker) filme les yeux et calcule, 60 à 1000 fois par seconde, le point de l'écran regardé. Le projet d'entraînement contient un enregistrement **fictif** : une personne regarde 16 publicités pour une tisane, 5 secondes chacune. Dans la moitié des publicités, le visage **regarde le produit** ; dans l'autre, il **regarde le spectateur**.

Question de l'étude : la direction du regard du visage oriente-t-elle l'attention vers le produit ?

:::débutant
Les yeux ne balaient pas l'image en continu : ils s'arrêtent (les **fixations**, environ 250 ms) puis sautent (les **saccades**). On ne traite l'information que pendant les fixations ; ce sont elles qu'on mesure.
:::

:::avancé
Le fichier est au format CSV générique (`time`, `x`, `y`, `pupil`, `trial`, `condition`) à 120 Hz. Les mêmes analyses fonctionnent sur un export Tobii, un .asc EyeLink ou un export Pupil Labs.
:::

## Étape : Ouvrir l'enregistrement
cible: onglet:Oculométrie
vérifier: oculo_charge

Dans la barre de gauche, cliquez sur **🧬 Biosignaux**, puis sur le sous-onglet **👁 Oculométrie**, et choisissez **Publicités (entraînement, fictif)** dans la liste « Enregistrement ». Parcourez les essais avec la liste « Essai » : les fixations s'affichent sur la publicité, numérotées dans l'ordre.

## Étape : Contrôler la qualité
cible: oculo_menus
vérifier: resultat "Oculométrie – Fixations et saccades"

Menu **Analyse oculométrique › Fixations et saccades**. Dans « Résultats », regardez la part de **données perdues** et la **durée moyenne des fixations**.

## Étape : Dessiner la zone « Prix »
cible: oculo_stimulus
vérifier: oculo_zone Prix

Trois zones existent déjà (Visage, Slogan, Produit). Cochez **✏️ Dessiner une zone**, tracez un rectangle autour de l'étiquette **4,90 €** en bas à droite en laissant une petite marge, et nommez-le **Prix**. Gardez « Zones communes à tous les essais ».

## Étape : Mesurer les zones
cible: oculo_menus
vérifier: resultat "Oculométrie – Zones d'intérêt (AOI)" Produit

Menu **Analyse oculométrique › Zones d'intérêt (AOI)…**, cochez **Envoyer les mesures… dans l'affichage des données**, puis **OK**.

## Étape : Carte de chaleur
cible: oculo_menus
vérifier: resultat "Oculométrie – Carte de chaleur"

Menu **Analyse oculométrique › Carte de chaleur…**, puis **OK**. Comparez les deux publicités.

## Étape : Interpréter
cible: quant_resultats
vérifier: interpretation_ouverte

Cliquez sur **« 🔎 Interpréter ce résultat »** sous les zones d'intérêt. Quelle zone est regardée en premier ? Dans quelle condition le produit est-il le plus regardé ?

## Interpréter

Le visage capte le regard en premier (TTFF le plus court) : les visages attirent l'attention. Mais quand le visage **regarde le produit**, le spectateur passe beaucoup moins de temps sur le visage et davantage sur le produit et le prix : il suit la direction du regard (**attention conjointe**). Quand le visage regarde le spectateur, il retient l'attention à lui.

Comme pour l'EEG, ces tests comparent les essais d'**une seule** personne. Dans une vraie étude, calculez le temps sur le produit par participant et par condition (les mesures envoyées dans l'affichage des données servent à cela), puis comparez les conditions avec un test t apparié.

Gabarit APA (avec **vos** valeurs) :

> Le temps total de fixation sur le produit était plus long lorsque le visage regardait le produit (*M* = … ms) que lorsqu'il regardait le spectateur (*M* = … ms), *t*(…) = …, *p* … .

## Quiz

### Que mesure le TTFF ?
- [x] le délai avant le premier regard sur une zone
- [ ] la durée totale passée sur une zone
- [ ] le nombre de retours sur une zone
> Un TTFF court indique qu'une zone capte l'attention rapidement.

### Pourquoi laisser une marge autour d'une zone d'intérêt ?
- [ ] pour augmenter artificiellement le temps de fixation
- [x] parce que l'oculomètre a une précision limitée (0,5 à 1°)
- [ ] parce que les zones doivent toutes avoir la même taille
> Une zone trop serrée perd des fixations qui portaient pourtant sur l'objet.

### Une carte de chaleur suffit-elle pour conclure que deux publicités diffèrent ?
- [ ] oui, si les couleurs sont différentes
- [x] non, elle décrit ; il faut des mesures par zone et un test statistique
- [ ] oui, si elle porte sur plus de 10 essais
> Les cartes masquent la variabilité et l'ordre du regard.
