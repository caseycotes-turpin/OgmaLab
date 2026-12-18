# External AI assistant access (MCP) — data, ethics and responsibility
# Accès des assistants IA externes (MCP) — données, éthique et responsabilité

*English version first; la version française suit.*

## English

OgmaLab works offline. The optional **external AI assistant access** lets software that supports the Model Context Protocol (MCP), such as Claude Desktop, read the data of the project open in OgmaLab and run OgmaLab's statistics.

**It is off by default.** You turn it on project by project, in **File › External AI assistant (MCP)**, after reading an information screen and confirming that you accept the responsibility described below.

### What leaves your computer

Everything the assistant reads is sent to the AI provider's servers, outside your computer and sometimes in another country, and is processed under that provider's terms of use and privacy policy. This can include document text, coded excerpts, annotation notes, the names of documents and themes, statistical results and bibliographic references. OgmaLab does not control this processing.

### Your responsibility

**You alone are responsible for making sure that this sharing complies** with every rule that applies to your data, including:

- privacy and personal-data protection laws (for example the GDPR in Europe, Québec's Law 25, PIPEDA in Canada, HIPAA in the United States, and any other law that applies to you or your participants);
- your research ethics approval and the approved protocol;
- the consent forms signed by participants;
- confidentiality and data-sharing agreements;
- the policies of your institution, your partners and your funders.

Before you turn access on, check in particular that the protocol and the participants' consent allow their data to be transferred to an external AI service. OgmaLab and its authors give no legal advice and make no guarantee that a given use is compliant.

### Safeguards built into OgmaLab

These safeguards reduce risk. They do not replace your own assessment.

- Access is off by default, set per project, and needs an explicit confirmation. The date of that confirmation is recorded in the project.
- You choose the categories you share: structure, texts, statistics, bibliography, coding suggestions. You can also exclude individual documents.
- Statistics are computed by OgmaLab, and only aggregated results are returned. Data rows are never sent. Frequency tables are refused for variables that look like identifiers.
- The assistant cannot change the project. Its coding suggestions are applied only if you accept them one by one.
- Every request is recorded in the project's access log (File › External AI assistant (MCP) › Access log).
- Access requires a token that OgmaLab generates. You can change the token at any time, and turning access off takes one click.

### Good practice

- Prefer anonymised or de-identified data, and remove names and identifying details from transcripts and document names.
- Share only what the analysis needs.
- Check the AI's outputs: quotes, codes and interpretations remain your scientific responsibility.
- For fully offline analysis, use OgmaLab's built-in Ollama assistant, which runs on your computer.

### Disclaimer

OgmaLab is provided "as is", under the MIT License, without warranty of any kind. Its authors are not responsible for how this feature is used, nor for processing carried out by third-party services.

---

## Français

OgmaLab fonctionne hors ligne. L'**accès des assistants IA externes**, facultatif, permet à un logiciel compatible avec le Model Context Protocol (MCP), comme Claude Desktop, de lire les données du projet ouvert dans OgmaLab et de lancer les statistiques d'OgmaLab.

**Il est désactivé par défaut.** Il s'active projet par projet, dans **Fichier › Assistant IA externe (MCP)**, après la lecture d'un écran d'information et la confirmation que vous assumez la responsabilité décrite ci-dessous.

### Ce qui quitte votre ordinateur

Tout ce que l'assistant lit est envoyé aux serveurs du fournisseur de l'IA, hors de votre ordinateur et parfois dans un autre pays. Ces données sont traitées selon les conditions d'utilisation et la politique de confidentialité de ce fournisseur. Il peut s'agir du texte des documents, des extraits codés, des notes d'annotation, des noms des documents et des thèmes, des résultats statistiques et des références bibliographiques. OgmaLab ne contrôle pas ce traitement.

### Votre responsabilité

**Vous êtes l'unique responsable de la conformité de ce partage** à toutes les règles qui s'appliquent à vos données, notamment :

- les lois sur la protection des renseignements personnels et des données, par exemple le RGPD en Europe, la Loi 25 au Québec, la LPRPDE au Canada, HIPAA aux États-Unis, ou toute autre loi qui s'applique à vous ou à vos participants ;
- votre certificat d'éthique de la recherche et le protocole approuvé ;
- les formulaires de consentement signés par les participants ;
- les ententes de confidentialité et de partage de données ;
- les politiques de votre établissement, de vos partenaires et de vos bailleurs de fonds.

Avant d'activer l'accès, vérifiez en particulier que le protocole et le consentement des participants autorisent le transfert de leurs données à un service d'IA externe. OgmaLab et ses auteurs ne donnent aucun avis juridique et ne garantissent pas qu'un usage donné est conforme.

### Protections intégrées à OgmaLab

Ces protections réduisent les risques. Elles ne remplacent pas votre propre évaluation.

- L'accès est désactivé par défaut, se règle projet par projet et demande une confirmation explicite, dont la date est enregistrée dans le projet.
- Vous choisissez les catégories partagées (structure, textes, statistiques, bibliographie, suggestions de codage) et pouvez exclure des documents.
- Les statistiques sont calculées par OgmaLab, qui ne renvoie que des résultats agrégés, jamais les lignes de données. Les tableaux de fréquences sont refusés pour les variables qui ressemblent à des identifiants.
- L'assistant ne peut rien modifier. Ses suggestions de codage ne s'appliquent que si vous les acceptez une par une.
- Chaque demande est notée dans le journal des accès du projet (Fichier › Assistant IA externe (MCP) › Journal des accès).
- L'accès exige un jeton généré par OgmaLab. Vous pouvez changer ce jeton à tout moment, et la désactivation se fait en un clic.

### Bonnes pratiques

- Privilégiez des données anonymisées ou dépersonnalisées : retirez les noms et les détails identifiants des verbatims et des noms de documents.
- Ne partagez que ce dont l'analyse a besoin.
- Vérifiez les réponses de l'IA : citations, codes et interprétations restent votre responsabilité scientifique.
- Pour une analyse entièrement hors ligne, utilisez l'assistant Ollama intégré à OgmaLab, qui fonctionne sur votre ordinateur.

### Avertissement

OgmaLab est fourni « tel quel », sous licence MIT, sans garantie d'aucune sorte. Ses auteurs ne sont pas responsables de l'usage qui est fait de cette fonction, ni des traitements effectués par des services tiers.
