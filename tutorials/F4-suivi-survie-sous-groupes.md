---
id: F4-suivi-survie-sous-groupes
parcours: F
ordre: 4
titre: Suivi répété, survie et sous-groupes
durée: 30 min
---

## Au-delà du critère principal

Un essai mesure souvent le critère **plusieurs fois**, suit les participants **jusqu'à un événement** et se demande si l'effet est le même **pour tous**. Chaque question demande une méthode adaptée :

- **Suivi longitudinal** : un modèle linéaire mixte avec l'interaction **bras × temps** utilise toutes les mesures disponibles, même celles des participants qui ont manqué une visite.
- **Survie** : quand le critère est un **délai** (temps avant une rechute), certains participants terminent leur suivi sans événement ; on dit qu'ils sont **censurés**. Kaplan-Meier, le log-rank et le modèle de Cox en tiennent compte.
- **Sous-groupes** : seul le **test d'interaction** dit si l'effet varie ; un sous-groupe « significatif » et un autre « non significatif » ne prouvent rien.

:::débutant
Un participant **censuré** n'a pas rechuté pendant ses 30 semaines de suivi : on ne sait pas s'il rechutera plus tard. L'exclure ou le compter comme « sans rechute » fausserait le résultat ; l'analyse de survie utilise exactement l'information disponible.
:::

:::avancé
Le **rapport de risques** (HR) de Cox suppose des risques proportionnels : vérifiez que les courbes ne se croisent pas (un avertissement apparaît si les résidus de Schoenfeld varient avec le temps). Pour les sous-groupes, limitez-vous à ceux prévus au protocole et rapportez-les tous, avec leur test d'interaction.
:::

## Étape : Le suivi répété
cible: quant_menus
vérifier: resultat "Essais cliniques – Suivi longitudinal (bras × temps)" isi_6sem

Gardez le jeu **Essai SOMMEIL**. Menu **Analyse › Essais cliniques › Suivi longitudinal (bras × temps)…**

- Mesures répétées : **isi_initial**, **isi_6sem**, **isi_12sem** (dans cet ordre) ; bras : **bras**
- Noms des temps : `Initial;6 sem.;12 sem.` ; **OK**.

À quel moment l'écart entre les bras apparaît-il ?

## Étape : Le délai avant rechute
cible: quant_menus
vérifier: resultat "Essais cliniques – Analyse de survie" rechute

Menu **Analyse › Essais cliniques › Analyse de survie (Kaplan-Meier, Cox)…**

- Durée de suivi : **semaines_suivi** ; événement : **rechute** ; bras : **bras** ; valeur de l'événement : **1** ; **OK**.

Lisez les courbes, les durées médianes, le log-rank et le **HR**.

## Étape : Lire l'aide sur les sous-groupes
cible: quant_menus
vérifier: aide_ouverte

Ouvrez **Analyse › Essais cliniques › Analyse en sous-groupes…** et cliquez sur **« ❓ Quand utiliser ce test ? »**. Lisez la partie « Conditions d'application ».

## Étape : L'analyse en sous-groupes
cible: quant_menus
vérifier: resultat "Essais cliniques – Analyse en sous-groupes" sexe

Dans la même boîte :

- Critère : **isi_12sem** ; bras : **bras** ; sous-groupes : **sexe**, **site**
- Type de critère : **Moyenne** ; **OK**.

Regardez le graphique en forêt et la colonne **Sig. de l'interaction**.

## Interpréter

Les deux bras partent du même niveau ; l'écart apparaît dès 6 semaines (environ −2,4 points) et grandit à 12 semaines (environ −3,5) : l'interaction bras × temps est nettement significative. La rechute survient plus tard avec la TCC-I : la durée médiane sans rechute passe d'environ 26 à 52 semaines et le HR est d'environ **0,5** (risque instantané de rechute divisé par deux). Enfin, l'effet ne varie ni selon le sexe ni selon le site : les intervalles se recouvrent autour de l'effet global.

Gabarit APA (avec **vos** valeurs) :

> Un modèle linéaire mixte a montré une interaction bras × temps (χ²(…) = …, *p* …). La rechute était moins fréquente dans le bras TCC-I (log-rank χ²(1) = …, *p* … ; HR = …, IC 95 % […]). L'effet ne différait pas selon le sexe (interaction *p* = …) ni le site (*p* = …).

## Quiz

### Pourquoi préférer le modèle mixte à l'ANOVA à mesures répétées ici ?
- [ ] parce qu'il est plus simple
- [x] parce qu'il garde les participants qui ont manqué une visite
- [ ] parce qu'il donne toujours des p plus petits
> L'ANOVA à mesures répétées exclut toute personne à qui il manque une mesure.

### Un HR de 0,52 signifie…
- [x] qu'à chaque instant, le risque de rechute est environ deux fois plus faible dans le bras TCC-I
- [ ] que 52 % des participants rechutent
- [ ] que la rechute survient 52 semaines plus tard
> Le HR compare les risques instantanés d'événement entre bras.

### L'effet est significatif chez les femmes mais pas chez les hommes, et l'interaction n'est pas significative. On conclut…
- [ ] que l'intervention ne marche que chez les femmes
- [x] que rien n'indique un effet différent selon le sexe
- [ ] qu'il faut refaire l'essai chez les hommes
> Le sous-groupe des hommes est plus petit, donc moins puissant ; seule l'interaction teste la différence d'effet.
