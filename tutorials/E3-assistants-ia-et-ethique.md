---
id: E3-assistants-ia-et-ethique
parcours: E
ordre: 3
titre: Assistants IA externes : accès MCP et éthique
durée: 12 min
---

## Deux façons de travailler avec une IA

OgmaLab propose deux types d'assistants :

- le **tuteur Ollama**, intégré, qui fonctionne **sur votre ordinateur** : rien ne sort ;
- l'**accès des assistants IA externes (MCP)**, facultatif : un logiciel comme Claude Desktop peut lire le projet ouvert, lancer les statistiques d'OgmaLab et proposer des codes. Ses réponses sont souvent plus riches, mais **les données qu'il lit quittent votre ordinateur**.

Le MCP (Model Context Protocol) est une norme ouverte qui permet à un assistant IA d'utiliser les outils d'un logiciel. OgmaLab n'expose que des outils de **lecture**, de **calcul** et de **suggestion**.

## Ce qui quitte l'ordinateur

Tout ce que l'assistant lit est envoyé aux serveurs du fournisseur de l'IA, parfois dans un autre pays, et traité selon ses conditions : textes, extraits codés, noms des documents et des thèmes, résultats statistiques, références.

:::débutant
Les **noms des documents** comptent aussi : « Entretien – Camille, 22 ans, infirmière à Rimouski » identifie presque une personne. Renommez les documents avant de partager.
:::

## Votre responsabilité

**Vous êtes l'unique responsable de la conformité de ce partage** : lois sur la protection des renseignements personnels (RGPD, Loi 25 au Québec, LPRPDE, HIPAA…), certificat d'éthique et protocole approuvé, consentement des participants, ententes de confidentialité, politiques de votre établissement et de vos bailleurs de fonds.

Avant d'activer l'accès, posez-vous trois questions :

1. Le **formulaire de consentement** autorise-t-il le transfert des données à un service externe ?
2. Le **protocole approuvé** par le comité d'éthique le prévoit-il ?
3. Les données sont-elles **anonymisées ou dépersonnalisées** ?

Si la réponse à l'une de ces questions est non ou incertaine, n'activez pas l'accès : utilisez le tuteur Ollama, hors ligne, ou demandez d'abord l'avis de votre comité d'éthique.

:::avancé
Un amendement au protocole est souvent nécessaire pour ajouter un traitement par un service d'IA en nuage. Décrivez le fournisseur, le pays de traitement, les catégories de données, la durée de conservation chez le fournisseur et les mesures de dépersonnalisation.
:::

## Les protections d'OgmaLab

**Fichier › Assistant IA externe (MCP)…** :

1. **Information et activation** : l'accès est désactivé par défaut ; il s'active projet par projet, après confirmation. La date est enregistrée.
2. **Données partagées** : vous cochez les catégories (structure, textes, statistiques, bibliographie, suggestions) et les documents visibles.
3. **Connecter un logiciel d'IA** : ajout à Claude Desktop en un clic, ou configuration à copier.
4. **Journal des accès** : chaque demande de l'assistant y est notée.

Les statistiques sont calculées par OgmaLab, qui ne renvoie que des résultats agrégés, jamais les lignes de données. L'assistant ne peut rien modifier : ses **suggestions de codage** attendent votre décision (**Fichier › Suggestions de codage de l'assistant…**).

:::débutant
Une suggestion acceptée devient un codage comme les autres : relisez-la. Les citations, les codes et les interprétations restent votre responsabilité scientifique.
:::

## Quiz

### Qui est responsable de la conformité légale et éthique d'un partage par MCP ?
- [ ] Les auteurs d'OgmaLab
- [ ] Le fournisseur de l'IA
- [x] L'utilisateur qui active l'accès
> OgmaLab est fourni « tel quel » ; c’est à vous de vérifier vos obligations (lois, éthique, consentement).

### Quelle option garde toutes les données sur votre ordinateur ?
- [x] Le tuteur Ollama intégré
- [ ] L'accès MCP avec les textes décochés
- [ ] L'accès MCP avec un nouveau jeton
> Même limité, l'accès MCP envoie au fournisseur ce que l'assistant lit.

### L'assistant propose un codage. Que se passe-t-il ?
- [ ] Le codage est ajouté immédiatement
- [x] La suggestion attend que vous l'acceptiez ou la refusiez dans OgmaLab
- [ ] Le codage est envoyé au comité d'éthique
> Rien n'est écrit dans le projet sans votre accord.
