---
id: B3-livre-de-codes
parcours: B
ordre: 3
titre: Construire un livre de codes et une hiérarchie
durée: 20 min
---

## Le livre de codes

Le **livre de codes** (codebook) décrit chaque code pour qu'il soit appliqué de la même façon tout au long de l'analyse, et par d'autres personnes. Pour chaque code, on note :

- le **nom** (court, explicite) ;
- la **définition** : ce que le code recouvre ;
- les critères d'**inclusion** et d'**exclusion** : quand l'utiliser, quand ne pas l'utiliser ;
- un **exemple** typique tiré des données, et si possible un **contre-exemple**.

:::débutant
Sans définition, un même code finit par désigner des choses différentes au fil des semaines. Le livre de codes vous protège de cette dérive.
:::

## Organiser les codes en hiérarchie

Dans OgmaLab, la barre oblique `/` crée un niveau : `Manifestations du stress/Sommeil` place « Sommeil » sous « Manifestations du stress ». Une hiérarchie claire :

- regroupe des codes de **même nature** sous un parent ;
- évite les parents « fourre-tout » (« Divers », « Autres ») ;
- reste **peu profonde** (deux ou trois niveaux suffisent en général).

:::avancé
Ce regroupement correspond au **codage axial** de la théorisation ancrée, ou au passage des codes aux thèmes candidats en analyse thématique. Si plusieurs personnes codent, le livre de codes permet de mesurer l'accord inter-juges (kappa de Cohen) sur un échantillon de passages ; OgmaLab ne le calcule pas encore : faites coder un même document par deux personnes et comparez les extraits par thème.
:::

## Étape : Créer un code hiérarchique
cible: bouton_coder
vérifier: theme_existe Manifestations du stress

Ouvrez **« Entretien 01 – Camille »**. Sélectionnez le passage où elle dit qu'elle dort mal et se réveille la nuit, puis codez-le : `Manifestations du stress/Sommeil`

## Étape : Ajouter un code frère
cible: editeur
vérifier: codes_nouveaux 1

Ouvrez **« Entretien 02 – Mehdi »** et codez le passage sur les maux de tête, l'irritabilité et l'impatience : `Manifestations du stress/Irritabilité`

Les deux codes apparaissent sous le même parent dans l'Explorateur.

## Étape : Réorganiser par glisser-déposer
cible: arbre

Dans l'Explorateur, **glissez** un code sur un autre pour le placer dessous. Par exemple, si vous avez créé `Sommeil` au premier niveau, déposez-le sur `Manifestations du stress`.

Déplacer un code ne change pas les passages codés : seul son classement change.

## Étape : Rédiger le livre de codes
cible: memos
vérifier: memos_nouveaux 1

Créez un mémo `Livre de codes`. Pour chaque code créé jusqu'ici, écrivez une ligne sur ce modèle :

`Manifestations du stress/Sommeil` : réveils, insomnies ou fatigue que la personne relie au stress. Inclure : effets sur le sommeil attribués aux études. Exclure : sommeil perturbé pour d'autres raisons (bébé, travail de nuit). Exemple (Camille) : « je me réveille la nuit en pensant à tout ce que je n'ai pas fini ».

## Étape : Vérifier l'usage d'un code
cible: arbre

**Double-cliquez** sur le thème `Manifestations du stress` : tous ses extraits s'affichent. Chaque extrait correspond-il bien à la définition ? Sinon, recodez-le ou affinez la définition, et notez la décision dans le mémo.

## Quiz

### Que contient une entrée du livre de codes ?
- [ ] Seulement le nom du code
- [x] Le nom, une définition, des critères d'inclusion et d'exclusion et un exemple
- [ ] La liste des participant·es
> Ces éléments permettent d'appliquer le code de façon cohérente.

### Comment créer un sous-code dans OgmaLab ?
- [x] Avec une barre oblique dans le nom, par exemple `Parent/Enfant`
- [ ] En écrivant le code en majuscules
- [ ] En codant deux fois le même passage
> La barre oblique crée un niveau dans la hiérarchie des thèmes.

### Un code parent « Divers » regroupant tout ce qui ne rentre nulle part est…
- [ ] une bonne pratique
- [x] à éviter : il cache des idées qui méritent d'être définies
- [ ] obligatoire
> Les codes fourre-tout empêchent d'analyser ce qu'ils contiennent.
