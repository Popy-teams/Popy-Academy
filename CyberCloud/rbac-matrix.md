# POPY · Matrice des droits par enfant et par classe

**Proposition du 22 décembre 2026 · Relecture métier avec Yacine et l’équipe backend**

Le rôle indique quelles actions une personne peut demander. Le lien avec l’enfant ou la classe détermine sur quelles données elle peut agir. Par exemple, enseigner dans une école ne suffit pas pour obtenir le rapport de tous ses élèves.

## Règles à valider

**Lié** demande une relation parent-enfant active et l’habilitation pour l’action concernée. **Classe** exige un enseignant affecté à la classe visée. **Élève** ajoute une inscription active dans cette classe et l’accord parental correspondant. **Non** signifie refus dans cette proposition. **À décider** reste refusé tant que l’équipe n’a pas défini la règle. L’élève peut toujours faire ses exercices locaux selon le profil prévu. Le tableau décrit les fonctions de gestion et de consultation.

| Opération | Enfant | Parent | Enseignant | AESH | Admin | Règle de portée | Source ou décision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Consulter les activités et la progression | Non | Lié | Élève | À décider | Non | Filtrer chaque ligne, le total et les résumés. | EF-61, EF-67 |
| Créer une activité de classe | Non | Non | Classe | À décider | Non | La diffusion est limitée aux élèves autorisés. | EF-65 |
| Ajouter un devoir | Non | Non | Classe | À décider | Non | Même périmètre pour les notifications. | EF-66 |
| Demander l’inscription d’un élève | Non | Non | Classe | Non | Non | La demande ne donne aucun droit de lecture. L’identification du destinataire reste à définir. | EF-64 et spécifications Web |
| Accepter ou retirer l’accord d’inscription | Non | Lié | Non | Non | Non | Vérifier le mandat et la demande correspondant à la classe et à l’enfant. | EF-64, règle de retrait proposée |
| Gérer le profil et les préférences du robot | Non | Lié | Non | Non | Non | Séparer les préférences autorisées des fonctions de sûreté. | EF-62 |
| Régler les notifications familiales | Non | Lié | Non | Non | Non | Vérifier aussi les droits juste avant l’envoi. | EF-63 |
| Ajouter un justificatif de compétence | À décider | À décider | À décider | À décider | Non | Bloqué jusqu’à décision sur les auteurs et les destinataires. | Fonction mentionnée dans le plan |
| Générer un rapport CSV ou PDF de classe | Non | Non | Élève | À décider | Non | Recalculer le périmètre pour chaque élève et chaque période. | EF-68 |
| Récupérer un rapport généré | Non | Non | Élève | À décider | Non | Vérifier le demandeur, la validité et toutes les lignes à la remise. Si un droit a changé, refuser et régénérer. | Extension proposée de T-02 et T-06 |
| Demander un export du profil familial | À décider | Lié | Non | Non | Non | Distinguer une demande de droits du rapport pédagogique de classe. Vérifier la représentation. | ENF-09, T-06 |
| Demander l’effacement d’un profil | À décider | Lié | Non | Non | Non | La demande ouvre le traitement prévu. Aucun effacement direct dans ce modèle. | EF-33 et ENF-09 |

## Correspondance à vérifier dans le contrat de l’API

Les noms suivants viennent du plan personnel. Leur présence, leurs paramètres et leur comportement actuel restent à confirmer. Cette correspondance ne vaut pas constat d’anomalie.

| Opération citée | Interprétation à vérifier | Décision nécessaire |
| --- | --- | --- |
| GET /activities | Liste d’activités ou progression individuelle | Appliquer le périmètre à chaque élément, même sans filtre explicite. |
| POST /activities | Création d’une activité pédagogique ou remontée d’un résultat | Séparer les deux usages. Le droit de créer une activité ne donne aucun droit de publier un résultat au nom d’un enfant. |
| POST /consents | Réponse du représentant habilité | Distinguer l’accord d’inscription des autres finalités. |
| POST /competencies/evidence | Dépôt d’un justificatif | Identifier auteurs et lecteurs avec Yacine. |
| POST /assignments | Devoir ou affectation | Lever l’ambiguïté du terme avant d’appliquer la règle. |

## Critères d’acceptation pour l’équipe backend

1. Un parent habilité accède à son périmètre. Aucune autre famille n’apparaît dans les données, le total, les exports ou les notifications.
2. Un enseignant peut proposer une inscription dans sa classe. Une demande en attente ne donne aucun accès pédagogique à l’enfant.
3. La fin de l’affectation ou de l’accord retire l’accès dès la décision suivante, y compris si la session reste ouverte.
4. Si le périmètre change entre la génération et le téléchargement d’un rapport, le service refuse l’ancien document et propose une nouvelle génération filtrée.
5. Le support technique et les rôles encore indéfinis ne reçoivent pas implicitement de droit pédagogique. Documenter séparément tout accès exceptionnel.

## Périmètre du modèle fourni

Le [modèle exécutable](../../tests/politique/modele.mjs) couvre les décisions de lecture, la portée des classes, les demandes, les préférences, la remise d’un rapport et le refus par défaut. Il simule une session déjà authentifiée. La MFA, les mandats réels, la persistance, les contenus des documents, le cache et le réseau restent à vérifier dans le produit. Les autorisations proposées sont à comparer à la matrice métier avant intégration.

**Points ouverts pour Yacine.** Quel représentant peut décider si deux responsables sont liés ? L’AESH a-t-il une délégation nominative et temporaire ? Qui peut déposer un justificatif ? Quel sort réserver aux copies déjà téléchargées après un retrait ?

**Références.** Cahier des charges V2.2, § 3.14 à 3.16 et § 4.3. Spécifications fonctionnelles V2, fonctionnalités Web des parents et enseignants. Dossier Cloud & Cybersécurité V1, § 3.6 et § 6.2. [OWASP · Contrôle des autorisations](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).
