---
id: F2-randomiser-et-aveugle
parcours: F
ordre: 2
titre: Randomiser les participants et gérer l'aveugle
durée: 20 min
---

## Randomiser au fil du recrutement

Une fois le plan créé (leçon précédente), chaque participant est randomisé **au moment de son inclusion**, après vérification de son éligibilité et de son consentement. OgmaLab lui attribue le prochain rang libre de sa strate : personne ne peut choisir le bras.

Dans un essai **en aveugle**, l'équipe ne voit que des codes (A, B) : ni les participants ni les évaluateurs ne savent qui reçoit quoi, ce qui évite que les attentes influencent les mesures. La **levée d'aveugle** révèle le vrai bras d'un participant ; elle est réservée aux urgences (par exemple un événement indésirable grave) et elle est **consignée** dans le journal d'audit.

:::débutant
Le **journal d'audit** garde la trace de chaque action : qui a randomisé qui, quand, et qui a levé l'aveugle et pourquoi. Il permet de démontrer, lors d'une inspection, que la randomisation a été respectée.
:::

:::avancé
Distinguez l'**allocation dissimulée** (impossible de prévoir le prochain bras avant l'inclusion : elle protège contre le biais de sélection) de l'**aveugle** (après l'inclusion : il protège contre les biais de performance et de mesure). Un essai ouvert peut, et doit, garder une allocation dissimulée.
:::

## Étape : Randomiser quatre participants
cible: rando_randomiser
vérifier: rando_participants 4

Dans l'onglet **🎲 Randomisation**, choisissez l'**Essai SOMMEIL** puis cliquez sur **🎲 Randomiser un participant…**

- Gardez l'identifiant proposé (P001), choisissez un **Site** ;
- cochez **J'ai vérifié l'éligibilité et le consentement**, puis **🎲 Randomiser**.

Recommencez jusqu'à **quatre participants**, en variant les sites. Le bras attribué n'apparaît que sous forme de code.

## Étape : Vérifier l'équilibre des bras
cible: rando_menus
vérifier: resultat "Randomisation – Rapport d'équilibre"

Menu **Rapports › Rapport d'équilibre des bras**. Le rapport s'ouvre dans les résultats de l'onglet **📈 Données quantitatives** : il compte les participants par strate et par bras.

## Étape : Lever l'aveugle d'un participant
cible: rando_levee
vérifier: rando_levee

Revenez à l'onglet **🎲 Randomisation** et cliquez sur **🔓 Levée d'aveugle…**

- Choisissez **P002** ;
- motif : « Événement indésirable grave : le médecin doit connaître le traitement » ;
- **🔓 Lever l'aveugle**.

Le vrai bras s'affiche, et la ligne du participant indique « aveugle levé ».

## Étape : Lire le journal d'audit
cible: rando_journal

Le **journal d'audit**, sous la liste des participants, retrace la création de l'essai, la génération de la liste, chaque randomisation et la levée d'aveugle avec son motif. Il peut être exporté (menu **Rapports › Exporter le journal d'audit (CSV)…**).

## Interpréter

Avec des blocs permutés, l'écart entre bras dans une strate ne dépasse jamais la moitié de la plus grande taille de bloc : votre rapport d'équilibre le confirme. Chaque action importante est datée et attribuée à un utilisateur, comme dans REDCap. La levée d'aveugle doit rester exceptionnelle : chaque levée est rapportée dans l'article, car elle peut affaiblir l'aveugle.

## Quiz

### Que protège l'allocation dissimulée ?
- [x] le choix des participants inclus (biais de sélection)
- [ ] la mesure du critère (biais de mesure)
- [ ] la puissance de l'essai
> Si l'on pouvait prévoir le prochain bras, on pourrait, même sans le vouloir, inclure ou écarter certains participants.

### Peut-on randomiser une seconde fois un participant dont le bras ne convient pas ?
- [ ] oui, si l'on note la raison
- [x] non, la randomisation est définitive
- [ ] oui, s'il n'a pas encore commencé l'intervention
> Re-randomiser détruit le hasard ; le participant reste analysé dans son bras d'origine (intention de traiter).

### Quand lever l'aveugle ?
- [ ] à la fin de chaque visite
- [x] seulement quand la sécurité du participant l'exige, avec un motif consigné
- [ ] quand le participant le demande par curiosité
> La levée d'aveugle est une mesure d'urgence, tracée dans le journal d'audit.
