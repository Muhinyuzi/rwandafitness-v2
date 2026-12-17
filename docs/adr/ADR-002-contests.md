# ADR-002 — Architecture du module Contests

- **Projet :** RwandaFitness v2 — MUJECLA Studios inc.
- **Date :** 2026-12-12
- **Statut :** Décision acceptée ; implémentation en cours, non publiée

## Contexte

Développer l'audience et la fidélisation de RwandaFitness grâce à des concours gratuits et sponsorisés, sur le modèle de campagnes promotionnelles récurrentes. Les sponsors peuvent être des gyms, des coachs ou des entreprises externes au fitness. La première version est un quiz bilingue EN/RW avec qualification par score et tirage au sort.

## Décision

Créer une application Django `contests`, indépendante des autres domaines mais reliée aux profils existants. Utiliser Django Admin pour la gestion éditoriale, Django REST Framework pour les futures API et Next.js pour le parcours public. Séparer configuration, participation, tirage et événements marketing. Ne pas exposer les réponses correctes avant la clôture.

## Modèle de domaine

| Modèle | Responsabilité |
|---|---|
| `Sponsor` | Identité, type, coordonnées, logo, état actif ; liens facultatifs vers `Gym` et `CoachProfile`. |
| `Contest` | Titre, slug, type, statut, dates, couverture, score minimal, mise en avant et créateur. |
| `ContestTranslation` | Titre, extrait, description et règles EN/RW. |
| `ContestSponsor` | Association concours/sponsor, rôle main/partner/prize et ordre. |
| `Prize` | Prix, sponsor facultatif, quantité, valeur indicative en RWF, ordre et image. |
| `PrizeTranslation` | Nom et description du prix par langue. |
| `Question` | Question anglaise, explication, image, points et ordre. |
| `QuestionTranslation` | Question et explication par langue. |
| `Choice` | Réponse anglaise, indicateur correct et ordre. |
| `ChoiceTranslation` | Texte de réponse par langue. |
| `Participation` | Utilisateur, concours, score, maximum, pourcentage, admissibilité, acceptation des règles et date. |
| `ParticipationAnswer` | Question, choix soumis, exactitude et points attribués. |
| `ContestDraw` | Tirage, opérateur, date, effectifs, notes et audit JSON. |
| `Winner` | Participation gagnante, prix, tirage, état, publication et remise. |
| `ContestEvent` | Événements view/start/submit/share/sponsor_click, utilisateur/session et sponsor éventuels. |

Les traductions sont uniques par objet et langue. Les sponsors peuvent réutiliser les informations des profils liés via `display_name`, `display_image`, `display_website` et `display_city`. Un sponsor externe ne nécessite aucun profil gym/coach. Les champs anglais de base sont synchronisés avec les traductions EN dans l'éditeur de questions.

## Relations principales

```mermaid
flowchart TD
    Gym --> Sponsor
    CoachProfile --> Sponsor
    Sponsor --> ContestSponsor
    Contest --> ContestSponsor
    Contest --> Prize
    Contest --> Question
    Question --> Choice
    Contest --> Participation
    User --> Participation
    Participation --> ParticipationAnswer
    Question --> ParticipationAnswer
    Choice --> ParticipationAnswer
    Contest --> ContestDraw
    ContestDraw --> Winner
    Participation --> Winner
    Prize --> Winner
    Contest --> ContestEvent
```

## Règles métier et intégrité

- Types prévus : `quiz`, `giveaway`, `challenge` ; seul le quiz est dans le périmètre initial.
- Statuts : `draft`, `published`, `closed`, `completed`, `canceled`.
- Fenêtre de participation : statut publié et `starts_at <= now < ends_at`. Fin strictement après le début ; tirage, si renseigné, après ou à la fin.
- Une participation par utilisateur et concours (contrainte unique). Consultation publique envisagée, authentification requise pour soumettre.
- Une question vaut au moins un point ; au moins deux choix et exactement une bonne réponse. La contrainte conditionnelle garantit au plus une bonne réponse ; le service de publication doit garantir son existence.
- Score minimal configurable de 0 à 100 %, défaut 100 %. Calcul exclusivement côté serveur ; vérifier l'appartenance de chaque question et choix au concours et empêcher les soumissions incomplètes ou dupliquées.
- Quantité de prix positive ; un gagnant actif au maximum par participation selon la contrainte retenue. Tirage aléatoire parmi les participants admissibles, sans dépasser les quantités disponibles, avec audit transactionnel.
- La validation `clean()` des modèles ne s'exécute pas automatiquement à chaque `save()` : les services doivent appliquer les invariants métier explicitement.

## Administration bilingue

`contests/forms.py` contient `QuestionAdminForm`, `ChoiceAdminForm` et `ChoiceInlineFormSet`. L'éditeur regroupe question, explication et réponses EN/RW sur une page. Les traductions EN sont générées automatiquement ; les traductions RW sont saisies directement. Le formset contrôle le nombre de choix, l'unicité des ordres et l'unique bonne réponse. Le changement de bonne réponse désactive l'ancienne avant d'enregistrer la nouvelle, dans une transaction.

`contests/admin.py` expose les sponsors, concours, prix et questions. Les choix sont consultables séparément mais modifiés depuis les questions. Participations, tirages, gagnants et événements sont en lecture seule. Le statut du concours est en lecture seule en attendant l'action de publication contrôlée.

Les protections contre les modifications après publication sont amorcées. Il reste à tester les accès indirects (inlines, déplacement de prix, accès concurrents) et les permissions de l'équipe.

## Service de publication — prochaine étape

Créer `contests/services/publication.py` et une action admin `Publish selected contests`. Validation centralisée : brouillon, dates valides, sponsor actif, prix, questions, choix, bonne réponse et traductions EN/RW du concours, des prix, des questions et des réponses. Sponsor et prix obligatoires pour le MVP. La publication doit être atomique et refuser tout concours incomplet. Les écritures concurrentes doivent partager une stratégie de verrouillage cohérente. Aucun service de publication n'est encore confirmé implémenté.

## API envisagée (non implémentée à ce stade)

Base `/api/contests/` :

| Méthode | Route relative | Usage |
|---|---|---|
| GET | `/` | Liste publique |
| GET | `current/` | Concours en cours |
| GET | `{slug}/` | Détail public sans solutions |
| POST | `{slug}/submit/` | Participation authentifiée |
| POST | `{slug}/share/` | Événement de partage |
| GET | `{slug}/winners/` | Gagnants publiés |
| GET | `my-participations/` | Historique personnel |
| GET | `{slug}/my-participation/` | Participation personnelle |

Langue via `?lang=en` ou `?lang=rw`. Les contrats JSON restent à définir. Frontend envisagé : `app/[locale]/contests`, détail par slug, résultat et historique personnel.

## Sécurité, analytics et exploitation

- Ne jamais transmettre `is_correct`, les explications révélatrices ou les solutions dans l'API publique avant clôture ; définir une politique de restitution après clôture.
- Contrôler authentification, permissions, débit des soumissions et événements ; traiter les doublons et tentatives de manipulation.
- Services transactionnels pour participation, score et tirage ; tester concurrence, idempotence et limites de stock.
- Mesurer vues, débuts, soumissions, partages et clics sponsor. Les événements bruts ne sont pas des visiteurs uniques ; définir les agrégations et la confidentialité avant les rapports commerciaux.
- Vérifier le cadre juridique rwandais des concours promotionnels, les règles publiques, les engagements sponsors, la protection des données et les conditions de remise des prix avant lancement réel.

## Alternatives et conséquences

Un quiz codé en dur est rejeté : il ne permet pas la gestion récurrente des campagnes. Un système de concours générique complet dès le départ est reporté pour limiter la complexité. L'éditeur Django personnalisé est préféré à une dépendance d'inlines imbriqués : moins de dépendances, mais davantage de tests de validation et de sauvegarde nécessaires.

## État vérifié au 12 décembre 2026

- Application, modèles, migrations et administration en place selon les validations locales rapportées.
- Sponsor local Fitness Point lié au gym existant ; concours de test `How Well Do You Know Fitness?`.
- Capture Django Admin : cinq questions ordonnées 1 à 5, quatre choix chacune, une bonne réponse chacune, traduction RW présente et choix traduits EN/RW. Total : 5 points et 20 choix.
- Prix fictif : un mois d'abonnement gym, valeur indicative 30 000 RWF. Aucun engagement commercial réel.
- Les indicateurs admin ne prouvent pas la complétude des traductions du concours/prix ni la robustesse transactionnelle. Le concours reste destiné au test en brouillon.

## Roadmap

- [x] Modèles, migrations et relations sponsors.
- [x] Administration et éditeur bilingue ; quiz de test.
- [ ] Service de publication et action admin.
- [ ] Serializers, vues et URLs REST.
- [ ] Services de participation et scoring.
- [ ] Tirage audité et gestion des gagnants.
- [ ] Frontend Next.js EN/RW.
- [ ] Analytics et rapports sponsors.
- [ ] Tests automatisés, sécurité, conformité et déploiement.

## Références et limites

Application `contests`, `gyms.models.Gym`, `coaches.models.CoachProfile`, historique de développement et capture admin du 12 décembre 2026. Branche proposée : `feature/contests` (nom effectif à vérifier). ADR rédigé sans inspection directe du dépôt ; les routes et services futurs sont des décisions de conception, pas des fonctionnalités disponibles.

## Contest duplication service

Implemented: 2026-12-12

Service:
- contests/services/duplication.py
- duplicate_contest(contest_id, created_by)

Architecture decisions:
- Atomic database transaction.
- New unique contest slug.
- New contest always created as DRAFT.
- Original contest duration preserved.
- Start, end and draw dates recalculated.
- Featured status disabled by default.
- Existing sponsors and media files reused.
- Independent prize, question and choice records.
- English and Kinyarwanda translations preserved.
- Correct answers and explanations preserved.
- Participations, draws, winners and analytics excluded.

Django Admin actions:
- Validate selected contests
- Publish selected contests
- Duplicate selected contests

Manual validation:
- Original contest successfully published.
- Contest successfully duplicated.
- Duplicated contest passed publication validation.
- Original contest remains published.
- Duplicated contest remains in DRAFT.

Remaining work:
- Automated duplication tests.
- Transaction rollback tests.
- Concurrent modification protection.
- Dedicated publication permissions.
- Shared media lifecycle management.
