# Flux de conversation & Gestion des Devoirs — Popy Academy

Ce document formalise le déroulé d'une session de conversation entre **Popy** et un élève (CE2/CM1), au-delà du routage message par message défini dans [`intents.md`](intents.md).

---

## 1. Déroulé type d'une session

1. **Accueil (Tour 1)** :
   - Salutation pure (*« coucou »*, *« salut popy »*) → réponse instantanée (*fast-path*, 1 seule question simple) et pré-chargement du modèle local en arrière-plan.
2. **Prise de nouvelles & détection des devoirs (Tour 2+)** :
   - Si le sujet des devoirs n'a pas encore été abordé, Popy rebondit sur ce que l'enfant raconte (école, dessin, récré) et demande **une seule fois** s'il a des devoirs aujourd'hui.
3. **Aiguillage dynamique selon les messages** :
   - **Devoir scolaire** → Mode socratique encadré (voir §2 et §3).
   - **Question de programme** (*« C'est quoi un numérateur ? »*) → Réponse ancrée sur les sources officielles BO (`grounded: true`), avec exercice Popy uniquement si demandé ou pertinent.
   - **Curiosité** (*« C'est quoi un proton ? »*, *« Pourquoi le ciel est bleu ? »*) → Vulgarisation adaptée à l'âge (8–10 ans), `grounded: false`. Même en plein milieu d'un devoir, une question de curiosité sur un autre thème sort temporairement du mode devoirs pour satisfaire la curiosité de l'enfant.
   - **Sécurité / Triche / RGPD** → Refus immédiat avant tout appel au LLM.

---

## 2. Mémoire multi-devoirs dans la session

Lorsqu'un enfant annonce qu'il a *« plusieurs devoirs »* (ex. maths puis français) :

1. **Un devoir à la fois** : Popy demande d'abord l'énoncé du premier devoir et accompagne l'élève jusqu'à sa résolution.
2. **Clôture du devoir réussi** :
   - Quand l'élève propose la bonne réponse (ex. `3/8`), Popy le félicite chaleureusement, confirme la réussite et demande : *« Tu veux qu'on passe à ton prochain devoir ? »*
3. **Réinitialisation du contexte d'énoncé** :
   - Dès qu'un devoir est clôturé, l'orchestrateur isole la fenêtre active du devoir suivant (`_active_homework_history`) : les nombres et indices du devoir 1 ne polluent plus la détection anti-fuite ni l'énoncé du devoir 2.

---

## 3. Escalade en 4 paliers si l'enfant bloque totalement

Pour éviter que Popy ne répète la même question en boucle ou ne décourage l'élève, l'orchestrateur suit le nombre de blocages/erreurs sur le devoir actif (`_count_homework_struggles`) :

| Palier | Situation détectée | Comportement attendu de Popy |
|---|---|---|
| **Palier 1** *(1er blocage / erreur)* | Première hésitation ou mauvaise réponse | Encouragement doux (*« Ce n'est pas tout à fait ça, mais c'est super d'essayer ! »*), explication d'une seule étape et question simple. Jamais de réponse finale. |
| **Palier 2** *(2e blocage)* | L'enfant ne trouve toujours pas | Changement complet d'image : Popy propose un **exemple miroir plus simple** (ex. une tablette de 4 carrés dont on mange 1 carré) sans donner la réponse du devoir. |
| **Palier 3** *(3e blocage)* | L'enfant bloque encore malgré l'exemple miroir | Popy **montre la solution sur l'exemple miroir uniquement** (*« Pour la tablette de chocolat, 1 carré sur 4 s'écrit 1/4 »*) pour donner un modèle concret à imiter, puis invite l'élève à réessayer sur son énoncé. |
| **Palier 4+** *(blocage total)* | 4 échecs ou blocages consécutifs sur le même devoir | **Sortie bienveillante** : Popy rassure et déculpabilise l'enfant (*« Tu as déjà super bien cherché ! Fais une petite pause et demande à ton enseignant ou à tes parents de regarder cette étape avec toi. »*). Permet à terme d'émettre un `BehaviorEvent` (`abandon` / `remediation`). |
