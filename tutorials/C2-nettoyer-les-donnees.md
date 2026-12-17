---
id: C2-nettoyer-les-donnees
parcours: C
ordre: 2
titre: Nettoyer les données et gérer les valeurs manquantes
durée: 20 min
---

## Pourquoi nettoyer ?

Une erreur de saisie peut fausser toute une analyse : un âge de 250 ans, une catégorie écrite de deux façons, un code de non-réponse (999) pris pour une vraie valeur. Avant toute analyse, on vérifie systématiquement :

1. les **valeurs impossibles** ou hors échelle (minimum et maximum de chaque variable) ;
2. les **incohérences d'écriture** dans les variables texte (« Master » et « master ») ;
3. les **valeurs manquantes** : combien, où, et pourquoi ;
4. les **valeurs extrêmes** plausibles mais atypiques.

:::débutant
On ne corrige jamais une donnée « au feeling » : on revient à la source (questionnaire papier, fichier d'origine) ou on la déclare manquante, et on note la décision dans un mémo.
:::

## Les valeurs manquantes

Les manquants ne sont pas tous équivalents :

- **manquant système** : la case est vide ;
- **manquant utilisateur** : une valeur codée (999, -1) déclarée comme manquante dans la colonne **Manquant** de l'affichage des variables.

OgmaLab exclut les manquants **analyse par analyse** : chaque test utilise toutes les observations complètes pour les variables concernées.

:::avancé
Ce qui compte est le **mécanisme** : manquants complètement aléatoires (MCAR), aléatoires conditionnellement aux autres variables (MAR) ou liés à la valeur elle-même (MNAR, par exemple des personnes très stressées qui ne répondent pas). Au-delà de 5 % de manquants, décrivez-les et comparez les répondant·es aux non-répondant·es ; l'imputation multiple est souvent préférable à la suppression.
:::

## Étape : Repérer une incohérence d'écriture
cible: quant_menus
vérifier: resultat "Fréquences" cycle

Menu **Analyse › Statistiques descriptives › Fréquences…** : placez **cycle** dans « Variables », puis **OK**.

Le tableau montre **quatre** modalités au lieu de trois : « master » a été saisi en minuscules pour quelques personnes.

## Étape : Corriger avec Recoder
cible: quant_menus
vérifier: valeurs_distinctes cycle 3

Menu **Transformer › Recoder…**

- Variable source : **cycle** ; Variable cible : laissez vide (recoder dans la même variable)
- Type du résultat : **Chaîne**
- Règles :

```
master = Master
ELSE = COPY
```

`ELSE = COPY` conserve les autres valeurs telles quelles. Relancez Fréquences pour vérifier : il ne reste que trois modalités.

## Étape : Vérifier les minimums et maximums
cible: quant_menus
vérifier: resultat "Descriptives" age

Menu **Analyse › Statistiques descriptives › Descriptives…** avec **age**, **sommeil** et **stress_post**. Le maximum de l'âge est-il plausible ? Les deux codes 999 sont-ils bien exclus (N = 148) ?

## Étape : Repérer les valeurs extrêmes
cible: quant_menus
vérifier: resultat "Explorer" sommeil

Menu **Analyse › Statistiques descriptives › Explorer…** avec **sommeil**. Dans la boîte à moustaches, les points isolés sont des valeurs atypiques. Plausibles ? On les garde, et on vérifiera plus tard que les résultats ne dépendent pas d'elles.

## Étape : Analyser un sous-groupe
cible: quant_menus
vérifier: filtre_actif

Menu **Données › Sélectionner des observations…** : saisissez `groupe == 2` pour ne garder que le groupe méditation. Le numéro de ligne des observations exclues est barré (elles ne sont pas supprimées) et la barre d’état indique combien sont retenues.

Quand vous avez terminé, revenez à toutes les observations : **Données › Toutes les observations (désactiver le filtre)**.

## Interpréter

Gardez une trace de chaque correction : la variable, la règle, le nombre d'observations touchées et la raison. Dans l'article, la section Méthode résume ces choix (« Trois saisies incohérentes du cycle d'études ont été harmonisées ; deux âges codés 999 ont été traités comme manquants. »).

## Quiz

### Une variable texte contient « Master » et « master ». Que se passe-t-il dans les analyses ?
- [ ] OgmaLab les regroupe automatiquement
- [x] Elles comptent comme deux catégories différentes
- [ ] L'analyse refuse de s'exécuter
> Il faut harmoniser l'écriture avant d'analyser.

### Une valeur extrême mais plausible doit…
- [ ] être supprimée systématiquement
- [x] être vérifiée, gardée si elle est correcte, et son influence examinée
- [ ] être remplacée par la moyenne
> Supprimer des valeurs vraies biaise les résultats ; on documente et on teste la robustesse.

### Sélectionner des observations…
- [ ] supprime définitivement les autres lignes
- [x] filtre temporairement les analyses sans rien supprimer
- [ ] trie le fichier
> Le filtre se désactive à tout moment.
