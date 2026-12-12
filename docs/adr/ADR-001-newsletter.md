# ADR-001 — Architecture du module Newsletter

- **Projet :** RwandaFitness v2 — MUJECLA Studios inc.
- **Date de documentation :** 2026-12-12
- **Statut :** Accepté, déployé ; validation initiale en production effectuée

## Contexte

RwandaFitness doit fidéliser son audience anglophone et kinyarwandophone par des campagnes éditoriales, sans dépendre exclusivement des réseaux sociaux. L'envoi doit respecter le consentement, éviter les doublons et rester administrable par l'équipe.

## Décision

Conserver un module Django dédié, PostgreSQL en production, Next.js pour l'inscription publique, Brevo SMTP pour le transport et Procrastinate pour l'exécution asynchrone. Séparer les abonnements, les campagnes et les livraisons individuelles.

## Modèle de domaine

| Modèle | Responsabilité |
|---|---|
| `Subscriber` | Email unique normalisé en minuscules, langue `en`/`rw`, état actif et confirmé, tokens UUID uniques de confirmation et désinscription, dates du cycle de vie. |
| `NewsletterCampaign` | Contenu bilingue, audience, état de campagne, autorisation administrative et orchestration de l'envoi. |
| `NewsletterDelivery` | Destinataire figé pour une campagne, état individuel, nombre de tentatives et suivi des résultats. |

`Subscriber` expose `can_receive_newsletter`, `confirm_subscription()`, `unsubscribe()` et `resubscribe()`. Une contrainte interdit un abonnement actif non confirmé. La livraison individuelle permet de prévenir les doublons et de reprendre les traitements de manière contrôlée.

## API et interface

- `POST /api/newsletter/subscribe/` : inscription.
- `POST /api/newsletter/confirm/` : confirmation du consentement.
- `POST /api/newsletter/unsubscribe/` : désinscription.
- Next.js : parcours public EN/RW.
- Django Admin : gestion des campagnes, audiences, emails de test, préparation, autorisation et envoi.

Les payloads exacts et les valeurs exhaustives des états restent à vérifier dans les serializers et modèles du dépôt.

## Flux métier

1. Inscription et envoi du lien de confirmation (double opt-in).
2. Confirmation par l'abonné ; seuls les abonnés admissibles peuvent recevoir une campagne.
3. Création et préparation de la campagne, sélection de l'audience et autorisation administrative.
4. Constitution des livraisons individuelles.
5. Dispatcher périodique (chaque minute) et traitement asynchrone par lots de 50.
6. Nouvelle vérification de l'admissibilité avant envoi via Brevo SMTP, avec contenu HTML et texte brut.
7. Enregistrement du résultat individuel et agrégation de l'état de campagne.

## Fiabilité et sécurité

- Verrouillage par campagne et prévention des doublons.
- Respect du consentement, de la langue et des permissions administratives.
- Pas de nouvelle tentative automatique lorsque le résultat SMTP est incertain : une reprise manuelle contrôlée évite un double envoi.
- Nettoyage des données techniques selon la politique documentée de sept jours ; vérifier le périmètre exact avant toute modification.
- Ne jamais exposer les tokens, secrets SMTP ou données personnelles dans les journaux publics.
- SQLite en développement selon la configuration ; PostgreSQL en production pour le traitement asynchrone et les verrous.

## Alternatives et conséquences

L'envoi synchrone depuis une requête HTTP est écarté : latence, interruption et reprise difficiles. Une plateforme marketing entièrement externe réduirait le contrôle sur les audiences et l'intégration métier. La solution retenue apporte davantage de contrôle et de traçabilité, mais exige une supervision des workers, du dispatcher et du transport SMTP.

## État constaté

- Migration `0005_newslettercampaign_authorized_at_and_more.py` et intégration Procrastinate réalisées ; fusion dans `main` au commit rapporté `8a0cb75`.
- Dernier bilan rapporté : 102 tests réussis (une documentation plus ancienne indiquait 69 ; ne pas confondre ces bilans).
- Test de production rapporté le 8 décembre 2026 : campagne 2 `sent`, un destinataire, livraison `sent`, `attempt_count=1`.
- Ce test ne démontre pas à lui seul la résistance aux pannes ou aux volumes importants.

## Exploitation et suites

- Commande de diagnostic documentée : `python manage.py send_newsletters --campaign-id 1 --dry-run` (vérifier l'ID et la disponibilité de la commande dans la version courante).
- Vérifier les scénarios de crash, reprise et déploiement systemd ; surveiller les échecs et les livraisons incertaines.
- RFC 8058 (désinscription en un clic) non implémenté selon le dernier état connu.
- Évaluer délivrabilité, montée en charge et segmentation future (notamment les coachs) avant extension.

## Références internes

`NEWSLETTER.md`, `ARCHITECTURE.md`, application `newsletter`, historique Git et validations rapportées en décembre 2026. ADR rédigé à partir de l'historique disponible, sans inspection du dépôt courant ; les détails non confirmés ne constituent pas un contrat d'API.
