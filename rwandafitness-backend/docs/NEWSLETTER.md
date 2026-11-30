# RwandaFitness — Documentation du module Newsletter

**Projet :** RwandaFitness — MUJECLA Studios inc.  
**Dernière mise à jour :** 28 novembre 2026  
**État :** développement local validé par 69 tests ; validation administrative finale et production à confirmer.

## 1. Objectif

Le module permet de collecter des abonnements confirmés, de créer des newsletters bilingues (anglais et kinyarwanda), de cibler des audiences et de gérer les envois depuis Django Admin. Le transport des emails repose sur Brevo via SMTP.

Un compte RwandaFitness ne constitue pas automatiquement un abonnement à la newsletter. Les audiences par rôle ciblent les comptes actifs et vérifiés qui disposent également d'un abonnement actif et confirmé dans la langue de la campagne.

## 2. Architecture

```text
Next.js (EN / RW)
    | REST API
Django / Django REST Framework
    |-- accounts.User
    |-- newsletter.Subscriber
    |-- newsletter.NewsletterCampaign
    |-- newsletter.NewsletterDelivery
    |-- Django Admin / CKEditor 5
    |-- Commande send_newsletters
    +-- SMTP Brevo
```

SQLite est utilisé en développement ; PostgreSQL est recommandé en production, notamment pour les verrouillages transactionnels.

### Organisation du backend

```text
newsletter/
├── models.py
├── serializers.py
├── services.py
├── views.py
├── urls.py
├── campaign_services.py
├── delivery_services.py
├── forms.py
├── admin.py
├── tests.py
├── test_campaigns.py
├── migrations/
├── management/commands/send_newsletters.py
└── templates/
    ├── newsletter/
    │   ├── campaign.html
    │   └── campaign.txt
    └── admin/newsletter/newslettercampaign/
        ├── change_form.html
        ├── send_test_email.html
        └── prepare_campaign.html
```

| Fichier | Responsabilité |
|---|---|
| `services.py` | Abonnement, confirmation, désabonnement, liens et emails de confirmation |
| `campaign_services.py` | Validation, nettoyage HTML, rendu, test email et préparation des destinataires |
| `delivery_services.py` | Réservation des envois, vérification d'admissibilité, SMTP, finalisation et récupération |
| `forms.py` | Formulaire de test et sélection des audiences |
| `admin.py` | Gestion administrative, statistiques et protection des campagnes |
| `send_newsletters.py` | Traitement manuel par lots et récupération |

## 3. Modèles de données

### Subscriber

- `email` : unique, normalisé en minuscules.
- `language` : `en` ou `rw`.
- `is_active`, `is_confirmed` : indicateurs d'abonnement.
- `confirmation_token`, `unsubscribe_token` : UUID uniques.
- `confirmation_sent_at`, `subscribed_at`, `confirmed_at`, `unsubscribed_at`, `updated_at` : historique.
- `can_receive_newsletter` : admissibilité de base (actif et confirmé).
- Méthodes : `confirm_subscription()`, `unsubscribe()`, `resubscribe()`.

La contrainte de base de données interdit un abonnement actif non confirmé.

### NewsletterCampaign

| Groupe | Champs |
|---|---|
| Contenu | `title`, `subject`, `preview_text`, `content` (CKEditor 5), `language` |
| Audience | `audience`, `selected_subscribers` (ManyToMany vers Subscriber) |
| État | `status`, `scheduled_at`, `started_at`, `completed_at` |
| Test | `test_sent_at`, `test_sent_to` |
| Historique | `created_at`, `updated_at` |

`get_eligible_subscribers()` centralise la sélection des destinataires. Les statistiques sont calculées à partir des livraisons associées.

### NewsletterDelivery

Une ligne représente un destinataire préparé pour une campagne.

- `campaign`, `subscriber` (nullable si supprimé), `email`, `language`.
- `status`, `attempt_count`, `provider` (Brevo), `provider_message_id`, `error_message`.
- `last_attempt_at`, `sent_at`, `created_at`, `updated_at`.
- Contrainte unique sur `(campaign, email)` pour empêcher les doublons.
- L'adresse et la langue sont conservées comme instantané lors de la préparation.

### accounts.User

Le rapprochement entre les comptes et les abonnés se fait par email normalisé, sans relation directe obligatoire. Les rôles utilisés sont `coach` et `client`. Les comptes doivent être actifs et avoir `email_verified=True` pour les audiences par rôle.

## 4. Audiences

| Valeur technique | Libellé | Sélection |
|---|---|---|
| `all_subscribers` | All subscribers | Tous les abonnés admissibles |
| `all_coaches` | All coaches | Abonnés associés à des coachs admissibles |
| `all_clients` | All clients | Abonnés associés à des clients admissibles |
| `coaches_and_clients` | All coaches and clients | Union des deux rôles |
| `custom` | Custom selection | Abonnés choisis manuellement |

Toutes les audiences exigent un abonnement actif et confirmé ainsi que la langue de la campagne. La sélection personnalisée utilise `FilteredSelectMultiple` dans Django Admin, avec recherche par nom, email, rôle et langue. Une sélection vide ou de langue incompatible est refusée par le formulaire. Le compteur est calculé après sauvegarde, pas en temps réel.

Les audiences automatiques ne nécessitent pas de sélection manuelle. Les comptes non abonnés ne sont pas ajoutés automatiquement. Une communication opérationnelle à tous les comptes, indépendamment de leur abonnement marketing, nécessiterait un flux distinct.

## 5. API publique

Préfixe : `/api/newsletter/`. Les trois endpoints acceptent POST sans authentification.

| Endpoint | Corps JSON | Fonction |
|---|---|---|
| `/api/newsletter/subscribe/` | `{"email":"user@example.com","language":"en"}` | Demander un abonnement |
| `/api/newsletter/confirm/` | `{"token":"UUID"}` | Confirmer l'abonnement |
| `/api/newsletter/unsubscribe/` | `{"token":"UUID"}` | Se désabonner |

La langue par défaut est `en`. Les réponses de succès comportent `success` et `message`. Les erreurs DRF peuvent utiliser `detail` ou des erreurs par champ.

Codes principaux : 200 succès, 400 données ou jeton invalides, 410 confirmation expirée, 429 limitation de débit, 503 échec d'envoi de confirmation, 405 méthode non autorisée.

### Cycle d'abonnement

1. L'utilisateur saisit son email dans le frontend.
2. Le backend crée ou retrouve l'abonné et envoie un lien de confirmation si nécessaire.
3. L'utilisateur ouvre le lien puis confirme explicitement.
4. L'abonnement devient actif et confirmé.
5. Le désabonnement désactive l'abonnement ; une réinscription nécessite une nouvelle confirmation.

Le lien de confirmation expire après 24 heures. Le délai entre deux emails de confirmation est de 5 minutes. Les limites de débit sont de 5 demandes d'abonnement par heure et de 30 actions de confirmation/désabonnement par heure (scope partagé). Les réponses d'abonnement restent génériques pour limiter la divulgation de l'existence d'une adresse.

## 6. Frontend Next.js

```text
components/Newsletter.tsx
app/[locale]/layout.tsx
app/[locale]/newsletter/confirm/[token]/page.tsx
app/[locale]/newsletter/unsubscribe/[token]/page.tsx
messages/en.json
messages/rw.json
```

Le formulaire Newsletter est intégré au layout avant le footer. Les pages de confirmation et de désabonnement utilisent une action explicite POST plutôt qu'une modification automatique lors de l'ouverture du lien. Les traductions sont gérées par next-intl (`Newsletter`, `NewsletterConfirm`, `NewsletterUnsubscribe`).

Liens générés :

```text
https://rwandafitness.com/en/newsletter/confirm/<token>
https://rwandafitness.com/rw/newsletter/unsubscribe/<token>
```

## 7. Gestion des campagnes

Accès : `/admin/newsletter/newslettercampaign/`.

1. Créer une campagne Draft avec titre interne, sujet, aperçu, langue, contenu et audience.
2. Enregistrer et vérifier le nombre de destinataires admissibles.
3. Cliquer sur **Send test email** et saisir une adresse de test.
4. Vérifier le rendu, les liens, le logo et l'expéditeur.
5. Après toute modification enregistrée du contenu ou de l'audience, refaire le test si invalidé.
6. Cliquer sur **Prepare campaign**, vérifier le résumé et confirmer.
7. La préparation crée les livraisons Pending et passe la campagne à Ready. Aucun email collectif n'est envoyé à cette étape.
8. Lancer la commande d'envoi explicitement pour la campagne souhaitée lorsque la configuration de production est validée.

### États des campagnes

```text
DRAFT -> READY -> SENDING -> SENT / PARTIAL / FAILED / CANCELED
```

| État | Signification |
|---|---|
| Draft | Modifiable, test possible |
| Ready | Destinataires préparés, contenu et audience verrouillés dans l'administration |
| Sending | Traitement en cours |
| Sent | Au moins un envoi accepté, aucun échec ni résultat incertain (des exclusions sont possibles) |
| Partial | Envois partiellement réussis ou résultats incertains |
| Failed | Aucun succès, échecs de traitement ou absence de résultat exploitable |
| Canceled | Tous les destinataires ont été exclus sans échec ni résultat incertain |

### États des livraisons

`pending` → `sending` → `sent`, `failed`, `skipped` ou `uncertain`.

- `skipped` : destinataire devenu inadmissible, notamment après désabonnement, changement de langue ou de rôle.
- `failed` : échec de préparation du message.
- `uncertain` : résultat SMTP inconnu ; aucun renvoi automatique.
- `sent` : accepté par le backend email, pas nécessairement reçu dans la boîte de réception.

La liste des destinataires est figée à la préparation ; les nouveaux abonnés ne sont pas ajoutés automatiquement. L'admissibilité est revérifiée lors de la réservation, de la préparation du message et juste avant SMTP.

## 8. Emails et Brevo

Les templates `campaign.html` et `campaign.txt` produisent un email multipart HTML/texte. Le contenu HTML est nettoyé avec BeautifulSoup et Bleach ; les liens et images relatifs sont convertis en URL absolues. Les emails réels contiennent un lien individuel de désabonnement et un en-tête `List-Unsubscribe`. Le test utilise le préfixe `[TEST]` et n'inclut pas de lien de désabonnement actif.

Identité visuelle : bleu `#078DB2`, vert `#075C38`, jaune `#FFD21A`.

Le domaine `rwandafitness.com` a été authentifié dans Brevo via les DNS DigitalOcean (code de validation, DKIM et DMARC). Les expéditeurs suivants ont été configurés :

- `noreply@rwandafitness.com` : notifications et confirmation.
- `newsletter@rwandafitness.com` : campagnes.
- `contact@rwandafitness.com` : identité de contact.

Une adresse expéditrice vérifiée ne constitue pas une boîte de réception. La réception ou redirection de contact doit être configurée séparément si nécessaire. Le test SMTP réel a été reçu dans Gmail ; les résultats détaillés SPF/DKIM/DMARC du message n'ont pas été confirmés.

## 9. Configuration environnement

Exemple de configuration de production, avec envoi collectif désactivé par défaut :

```dotenv
FRONTEND_URL=https://rwandafitness.com
DEFAULT_FROM_EMAIL="RwandaFitness <noreply@rwandafitness.com>"
CONTACT_NOTIFICATION_EMAIL=rwandafitness@gmail.com
NEWSLETTER_FROM_EMAIL="RwandaFitness <newsletter@rwandafitness.com>"
NEWSLETTER_CONTACT_EMAIL=rwandafitness@gmail.com
NEWSLETTER_COMPANY_ADDRESS="<adresse postale complète de l'entreprise>"
NEWSLETTER_LOGO_URL=https://rwandafitness.com/logo-rwandafitness-v8.png
NEWSLETTER_MEDIA_BASE_URL=https://rwandafitness.com
NEWSLETTER_SENDING_ENABLED=false
NEWSLETTER_STALE_DELIVERY_MINUTES=30
EMAIL_TIMEOUT=30
```

Conserver les paramètres SMTP Brevo existants dans les secrets d'environnement (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, configuration TLS selon le compte). Ne jamais committer les identifiants ni les jetons. Vérifier que `settings.py` charge effectivement ces variables et convertit les booléens et entiers.

En local, le logo peut utiliser `http://localhost:3000/logo-rwandafitness-v8.png`, mais ne sera pas accessible aux destinataires externes. Les envois réels exigent des URL HTTPS et une adresse postale valide. Le contrôle actuel des URL ne garantit pas à lui seul leur accessibilité publique.

## 10. Commandes d'administration

Depuis la racine du backend, avec l'environnement virtuel actif :

```bash
python manage.py migrate
python manage.py check
python manage.py test newsletter -v 2
```

La migration `newsletter.0003_newslettercampaign_audience_and_more` ajoute les champs d'audience et de sélection personnalisée.

### Simulation sans envoi

```bash
python manage.py send_newsletters --dry-run
python manage.py send_newsletters --campaign-id 1 --dry-run
```

### Envoi ciblé

Après validation de la configuration, activer explicitement `NEWSLETTER_SENDING_ENABLED=true` dans l'environnement du processus d'envoi.

```bash
# Remplacer 1 par l'identifiant réel de la campagne vérifiée.
python manage.py send_newsletters --campaign-id 1 --batch-size 100
```

Chaque exécution traite au plus un lot par campagne. Répéter si des livraisons Pending restent. Une campagne planifiée dans le futur ne peut pas démarrer avant sa date. Sans `--campaign-id`, la commande peut traiter plusieurs campagnes Ready ou Sending admissibles, y compris des campagnes Ready non planifiées : privilégier l'identifiant explicite. `--max-campaigns` limite le nombre de campagnes (10 par défaut).

### Récupération après interruption

```bash
python manage.py send_newsletters --recover-stale --dry-run
# Après arrêt effectif de tous les processus d'envoi :
python manage.py send_newsletters --recover-stale --workers-stopped
```

L'option `--campaign-id` permet de limiter la récupération. Le délai par défaut est de 30 minutes. Les livraisons Sending trop anciennes deviennent Uncertain ; vérifier manuellement les journaux Brevo avant toute décision de renvoi. Le drapeau `--workers-stopped` est une confirmation opérateur, pas une détection automatique des processus.

## 11. Tests automatisés

Résultat observé le 28 novembre 2026 : **69 tests réussis en 0,709 seconde, aucune erreur ni échec**.

| Suite | Nombre |
|---|---:|
| Abonnements (`tests.py`) | 24 |
| Campagnes et livraisons historiques | 30 |
| Audiences et formulaires supplémentaires | 15 |
| Total | 69 |

Couverture : inscription, normalisation, confirmation, expiration, désabonnement, réinscription, limitation de débit, échecs email, préparation, test email, langues, audiences, comptes inadmissibles, sélection personnalisée, changement de rôle avant ou pendant la préparation du message, doublons, lots, SMTP incertain, récupération et commandes.

Les tests utilisent le backend email en mémoire ; aucun envoi réel n'est nécessaire. Les messages de journal `TimeoutError` et `Newsletter confirmation email failed` sont attendus dans les scénarios simulés. Ces tests ne prouvent pas le fonctionnement du SMTP réel ni la concurrence PostgreSQL.

## 12. Checklist de mise en production

- [x] Migration des audiences appliquée localement.
- [x] Interface de sélection affichée dans Django Admin.
- [x] 69 tests automatisés réussis.
- [x] Domaine et expéditeurs Brevo configurés ; email de test reçu.
- [ ] Vérifier manuellement qu'une modification de l'audience ou de la sélection invalide le test précédent et masque Prepare campaign.
- [ ] Vérifier la sauvegarde de la sélection personnalisée et le compteur après rechargement.
- [ ] Vérifier Contact Us (notification à l'adresse de contact).
- [ ] Déployer backend et frontend sur DigitalOcean, appliquer les migrations et vérifier les paramètres.
- [ ] Vérifier les URL HTTPS, le logo public et l'adresse postale complète.
- [ ] Tester inscription, confirmation et désabonnement en production, en EN et RW.
- [ ] Vérifier le rendu mobile et les en-têtes d'authentification des emails.
- [ ] Préparer une campagne personnalisée avec une seule adresse contrôlée ; vérifier le compteur et lancer un dry-run ciblé.
- [ ] Autoriser temporairement l'envoi réel, exécuter la commande ciblée et vérifier le résultat et le lien de désabonnement.

## 13. Exploitation et limites connues

- L'envoi collectif est volontairement désactivé par défaut ; aucun bouton Send Campaign ni ordonnanceur automatique n'est requis pour le lancement.
- Utiliser un seul processus d'envoi en production jusqu'à validation d'une stratégie de verrouillage interprocessus. SQLite ne fournit pas les mêmes garanties de verrouillage que PostgreSQL.
- La vérification finale d'admissibilité réduit, sans supprimer totalement, la fenêtre de concurrence avant SMTP.
- Une acceptation SMTP ne garantit ni livraison finale ni lecture ; les rebonds et plaintes ne sont pas documentés comme intégrés au module.
- Le mécanisme de désabonnement actuel n'est pas une implémentation RFC 8058 one-click. Vérifier les exigences du fournisseur avant une montée en volume.
- Pour plusieurs processus web, prévoir un cache partagé pour les limites de débit.
- Protéger les accès Django Admin, les secrets SMTP et les données personnelles ; ne pas publier de jetons ou listes réelles dans Git.
- Vérifier les exigences applicables aux communications commerciales et conserver la preuve du consentement. Cette documentation ne constitue pas une validation juridique.

## 14. Périmètre et maintenance

Cette documentation décrit le module tel qu'il a été développé et discuté jusqu'au 28 novembre 2026. Elle repose sur les fichiers partagés et les résultats de tests communiqués ; elle n'est pas un audit complet du dépôt ou du serveur de production. Les étapes non confirmées sont laissées ouvertes dans la checklist.

Emplacement recommandé dans le dépôt : `docs/NEWSLETTER.md`.
