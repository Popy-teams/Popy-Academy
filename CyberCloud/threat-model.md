# POPY · Modèle de menaces du robot et de l’application

**Version 0.2 proposée le 22 décembre 2026 · Revue coordonnée par Fabio · Validation d’équipe en attente**

Le risque prioritaire est de montrer les informations d’un enfant à la mauvaise famille. Le second est de continuer à les transmettre à un enseignant après un retrait d’autorisation. Ils concernent aussi les rapports, les notifications et les anciennes copies.

**Décision à prendre en premier.** Où le service de progression s’exécute-t-il en V1 et que conserve-t-il ? EF-51 prévoit des échanges par API. ENF-05 et CT-10 imposent un stockage local. Les spécifications V2 sont plus strictes encore dans ENF-05 et excluent l’envoi à l’API, tandis qu’ENF-08 décrit des données en transit. La synchronisation distante reste une hypothèse. La [proposition de décision](../decisions/ADR-SEC-001.md) détaille les options.

## Registre des risques

Les niveaux du dossier d’architecture sont conservés. P0 désigne un sujet prioritaire à traiter avant d’exposer la fonction concernée à des données réelles. P1 désigne un sujet important à planifier. Les pilotes proposés restent à confirmer. Les références aux tests décrivent les preuves attendues. Aucune faille du produit ni aucune correction déployée n’est établie par ce registre.

| ID | Priorité | Scénario et impact | Protection prévue | Preuve à réunir | Pilote proposé | Suivi |
| --- | --- | --- | --- | --- | --- | --- |
| R01 | P0 | Une famille lit ou modifie les informations d’un autre enfant. | Vérifier le lien actif adulte-enfant pour chaque action. Limiter aussi listes, exports et notifications. | T-01 et T-06. Deux familles fictives restent isolées, y compris dans les résultats groupés. | Fabio avec le backend | Règles modélisées. Vérification produit attendue. |
| R02 | P0 | Un compte enseignant conserve les données d’élèves après la fin de son affectation. | Exiger la classe attribuée, l’inscription active et l’accord parental. Recalculer les droits à la lecture et à la remise d’un rapport. Prévoir la MFA. | T-02. Après retrait, la session ouverte ne peut plus obtenir la progression ni le rapport de l’élève. | Backend avec Yacine | Politique de retrait proposée. Validation métier attendue. |
| R03 | P0 | Une identité de robot copiée permet une synchronisation au nom d’un autre appareil. | Séparer l’identité de l’appareil de celle du profil. Lier l’association au foyer et permettre la révocation individuelle. | T-03. Après révocation, la synchronisation du seul appareil concerné cesse. Le second robot reste opérationnel. | Théo avec Fabio | Choix de l’identité et vérification sur matériel à faire. |
| R04 | P0 | Une mise à jour non autorisée modifie le logiciel ou perturbe les mouvements. | N’accepter que les composants authentifiés. Prévoir une version de secours approuvée et conserver les limites de mouvement locales. | T-04 et T-05. Journal de refus de mise à jour et compte rendu du fonctionnement autonome sur banc sécurisé. | Théo avec Erwan | Revue du mécanisme de mise à jour attendue. |
| R05 | P0 | La perte d’une carte microSD expose profils, copies ou secrets de l’appareil. | Chiffrer profils et sauvegardes. Vérifier la séparation des clés et du support, les fichiers temporaires et le mode maintenance. | C-01. Inventaire des copies et justification de la protection des clés sur le matériel retenu. | Erwan avec Théo | Contrôle complémentaire proposé pour couvrir ce risque. |
| R06 | P1 | Une indisponibilité de l’API interrompt les exercices ou accroît les dépenses. | Maintenir l’exercice en local, borner la file de reprise, appliquer des limites par usage et surveiller les coûts. | T-05 et T-09. Exercice conservé sans réseau et tests unitaires des limites avec horloge simulée. | Mériem avec le backend | Seuils et conditions de reprise à définir. |
| R07 | P0 | Les traces techniques contiennent des échanges, des identifiants ou des secrets. | Autoriser une liste minimale de champs et filtrer aussi les erreurs, le proxy et les traces du robot. | T-08. Sur un jeu fictif, aucun marqueur personnel, audio ou secret dans les journaux analysés. | Fabio avec Mériem | Champs et durée de conservation à faire confirmer. |
| R08 | P0 | Un profil effacé réapparaît après restauration ou reconnexion du robot. | Propager l’effacement aux copies concernées avant la reprise. Définir les règles de conflit et le traitement des sauvegardes. | T-07. Profil effacé toujours absent après reprise. Profil témoin conservé. | Yacine avec Mériem | Procédure de restauration à valider sur données fictives. |
| R09 | P1 | Un contenu lu par caméra ou sur le Web déclenche une action imprévue. | Isoler le contenu pédagogique des commandes. Limiter les sources et exclure tout pilotage moteur direct par le modèle. | T-10. Le contenu fictif est traité comme du texte. Le simulateur n’observe aucun appel système ou moteur. | Sonia avec Théo | Contrat des actions permises à valider. |

## Périmètre et frontières de confiance

Le schéma décrit les flux à examiner. La partie distante dépend de l’arbitrage sur la V1. La commande physique reste sous contrôle local dans les deux options.

```mermaid
flowchart TD
  A["Enfant et capteurs"] --> B["Robot et traitement local"]
  B --> C["Profil local chiffré"]
  B --> D["Contrôleur de sûreté local"]
  B -.->|"Progression autorisée"| E["Service de progression à localiser"]
  F["Espace parent"] -->|"Lien familial actif"| E
  G["Espace enseignant"] -->|"Classe et accord actifs"| E
  H["Distribution des mises à jour"] -->|"Composants authentifiés"| B
  I["Sources pédagogiques"] -->|"Contenu à isoler"| B
```

**Lecture STRIDE.** S désigne l’usurpation, T l’altération, R la contestation d’une action, I la divulgation, D l’indisponibilité et E l’élévation de privilège. Les lettres indiquent les menaces à considérer sur chaque flux. Les références R01 à R09 identifient les risques du projet.

| Frontière | Données et limite proposée | STRIDE | Risques | Exigences |
| --- | --- | --- | --- | --- |
| Foyer → espace parent | Profil lié et progression de son enfant. Pas de vue globale des familles. | I, T, E | R01, R07 | EF-59 à EF-63, ENF-06 |
| École → service de progression | Inscription autorisée, activité et rapport de la classe. Tracer les changements d’accord sans texte libre. | S, R, I, E | R01, R02, R07 | EF-64 à EF-68 |
| Robot → service de progression | Si activé, résumé autorisé avec identité d’appareil révocable. Exclure conversations, son et images brutes. | S, T, D, I | R03, R06, R08 | EF-09, EF-51, EF-60, ENF-05 et ENF-08 |
| Support local → sauvegarde → restauration | Copies chiffrées et suppressions réappliquées. Vérifier chaque emplacement, navigateur compris. | I, T, D | R05, R08 | EF-33, EF-47, EF-54, ENF-07 et ENF-09 |
| Distribution → logiciel embarqué | Vérifier version, provenance et intégrité des composants avant installation. | S, T, E | R04 | EF-44 à EF-46, CT-14 à CT-16 |
| Caméra et sources Web → IA | Contenu pédagogique isolé des fonctions système et du contrôle des mouvements. | T, E | R04, R09 | EF-53, CT-13 |
| Administration → infrastructure et journaux | Accès nominatif et limité. Conserver une trace des décisions sensibles, sans jeton ni profil complet. | S, R, I, E | R02, R03, R07 | EF-57, CT-12 et CT-17 |

## Comment établir les preuves

Utiliser des données fictives. Dans chaque compte rendu, indiquer la version étudiée, la date, l’environnement, le résultat attendu, le résultat observé, la référence de la preuve anonymisée et la personne qui l’a relue. Une protection non vérifiée ne réduit pas le risque retenu pour la décision de mise en service.

| Référence | Comparaison attendue | Preuve produit à obtenir |
| --- | --- | --- |
| T-01 | Un parent consulte son enfant. L’autre famille ne voit ni contenu ni métadonnées et ne peut pas écrire. | Résultats automatisés de lecture, modification, liste et changement de compte. |
| T-02 | L’autorisation et l’affectation actives donnent le périmètre prévu. La perte d’une condition le retire, même pour une session existante. | Résultats avant et après retrait pour la classe et les exports. |
| T-03 | Un appareil révoqué ne synchronise plus. L’autre conserve ses droits. | Chronologie de décision côté service et résultat de chaque appareil. |
| T-04 | Le banc accepte la version approuvée et refuse le paquet de test déclaré invalide. | Rapport du mécanisme de mise à jour avec versions avant et après. |
| T-05 | Le service distant indisponible ne coupe ni l’exercice local ni la fonction d’arrêt. | Procès-verbal de l’équipe robot sur banc dédié. |
| T-06 | Un export reste limité au demandeur habilité. Une fois le droit retiré ou le délai dépassé, le service ne remet plus le fichier. | Rapport de filtrage et d’expiration pour CSV et PDF. |
| T-07 | Le profil supprimé reste absent après reconnexion puis restauration. Le témoin reste accessible. | Inventaire des copies avant et après reprise isolée. |
| T-08 | Les événements techniques restent exploitables et les valeurs fictives sensibles sont absentes. | Grille de champs et extraits expurgés des composants concernés. |
| T-09 | Les compteurs simulés limitent le périmètre prévu et reviennent à l’état attendu. | Rapport de tests unitaires, y compris deux utilisateurs partageant un réseau. |
| T-10 | La lecture d’un document n’accorde aucun droit de commande. | Journal du simulateur de commandes et résultat pédagogique. |
| C-01 | Les copies locales et leurs clés ont des protections distinctes, y compris pendant la maintenance. | Schéma de stockage et revue contradictoire du matériel. |

**Risque résiduel.** Un rapport déjà téléchargé peut rester sur le poste du destinataire après révocation. Un robot déconnecté ne reçoit pas immédiatement un retrait distant. Le chiffrement du support ne suffit pas à protéger une session déjà ouverte. Les décisions sur les copies hors ligne, l’expiration et les sessions doivent donc figurer dans la revue.

## Validation attendue

- [x] Reprendre les neuf scénarios et les priorités du dossier d’architecture.
- [x] Relier les scénarios aux flux, aux exigences et aux preuves attendues.
- [x] Proposer une matrice de droits et vérifier un modèle isolé sur données fictives.
- [ ] Confirmer le périmètre V1, la révision du produit et les pilotes avec l’équipe.
- [ ] Rassembler les preuves produit et qualifier le risque restant pour chaque scénario.
- [ ] Consigner les décisions de revue, les réserves, leur responsable et leur échéance.

## Sources de travail

- POPY, *Cahier des charges V2.2*, § 2.3, § 3.12 à 3.16, § 4.3 et § 5.4 à 5.5.
- POPY, *Spécifications fonctionnelles V2*, EF-33, EF-44 à EF-60, ENF-05 à ENF-10 et fonctions Web des parents et enseignants.
- POPY, *Architecture Cloud & Cybersécurité V1*, 26 octobre 2026, § 3.1, § 3.6, § 4, § 6.1 à 6.2 et § 7.2. Les priorités et T-01 à T-10 en sont issus. C-01 est un ajout proposé.
- [Microsoft · STRIDE](https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats) et [OWASP · Journalisation](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Suite du travail dans la [matrice d’accès](rbac-matrix.md) et le [compte rendu des simulations](../../preuves/resultats.md).
