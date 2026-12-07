# RwandaFitness — Documentation de la newsletter

**Version :** 1.0 — 7 décembre 2026

**Projet :** RwandaFitness v2 / MUJECLA Studios inc.

**État :** développement validé localement ; déploiement du worker à réaliser.

## 1. Objectif

La newsletter permet de communiquer avec les abonnés, les coachs et les clients de RwandaFitness en anglais et en kinyarwanda. Elle sépare la préparation éditoriale, l'autorisation humaine et l'exécution des envois en arrière-plan.

## 2. Architecture

- Django : administration, modèles, services métier et commandes de maintenance.
- PostgreSQL : abonnés, campagnes, livraisons, jobs et événements Procrastinate.
- Procrastinate 3.12.0 : file de tâches PostgreSQL, dispatcher périodique et worker.
- Brevo : transport SMTP en production.
- Next.js : interface publique d'inscription et parcours de confirmation/désabonnement.

```mermaid
flowchart TD
 A[Inscription] --> B[Confirmation email]
 B --> C[Abonné confirmé]
 C --> D[Préparation de campagne]
 D --> E[Envoi de test]
 E --> F[Autorisation administrateur]
 F --> G[Campagne queued]
 G --> H[Procrastinate newsletter]
 H --> I[Worker par lots de 50]
 I --> J[SMTP Brevo]
 J --> K[Statut de livraison]
 K --> L[Finalisation campagne]
```

## 3. Organisation du backend

| Fichier | Responsabilité |
|---|---|
| `newsletter/models.py` | Abonnés, campagnes et livraisons |
| `newsletter/admin.py` | Administration, préparation, test et autorisation |
| `newsletter/forms.py` | Validation des formulaires d'autorisation et de programmation |
| `newsletter/campaign_services.py` | Préparation et autorisation métier |
| `newsletter/delivery_services.py` | Réservation, envoi, finalisation et récupération des livraisons |
| `newsletter/tasks.py` | Dispatcher périodique et traitement par lots |
| `newsletter/management/commands/send_newsletters.py` | Envoi manuel et récupération des livraisons |
| `newsletter/management/commands/cleanup_newsletter_jobs.py` | Rétention des jobs réussis |
| `newsletter/test_campaigns.py` | Tests métier |
| `newsletter/test_cleanup_jobs.py` | Six tests de la commande de nettoyage |
| `config/settings.py` | Configuration Django, SMTP et sécurité des envois |

## 4. Abonnés et consentement

Le système utilise le double opt-in. L'inscription seule ne suffit pas : l'adresse doit être confirmée avant de recevoir une campagne. Les abonnés disposent d'un lien de désabonnement individuel. La langue de l'abonné est `en` ou `rw`. La confirmation dispose d'une validité de 24 heures et d'un délai de renvoi de 5 minutes. Les requêtes publiques sont limitées en fréquence (inscription : 5/heure ; confirmation et désabonnement : 30/heure).

Les audiences disponibles comprennent tous les abonnés, les coachs, les clients, les deux groupes et une sélection personnalisée. L'appartenance à un groupe ne remplace pas le consentement. Les adresses sont normalisées et les destinataires sont enregistrés dans un instantané de campagne. L'éligibilité est revérifiée avant l'envoi.

## 5. Modèles et états

### NewsletterSubscriber

Conserve l'adresse, la langue, les indicateurs `is_active` et `is_confirmed`, les jetons de confirmation et de désabonnement ainsi que les dates associées.

### NewsletterCampaign

Conserve le contenu éditorial, l'audience, la programmation, les informations de test et les dates d'autorisation et de mise en file (`authorized_at`, `authorized_by`, `queued_at`).

| Statut | Signification |
|---|---|
| `draft` | Brouillon |
| `ready` | Campagne préparée, pas nécessairement autorisée |
| `queued` | Autorisation enregistrée, en attente de traitement |
| `sending` | Traitement en cours |
| `sent` | Envois terminés avec succès selon les règles métier |
| `partial` | Résultat partiel ou incertain |
| `failed` | Échec final |
| `canceled` | Campagne annulée selon les règles métier |

### NewsletterDelivery

Une ligne par destinataire de campagne. Elle conserve l'adresse, la langue, le statut, `attempt_count`, `last_attempt_at`, `sent_at`, le fournisseur et les informations d'erreur.

| Statut | Signification |
|---|---|
| `pending` | En attente |
| `sending` | Livraison réservée par un traitement |
| `sent` | Acceptée par le transport SMTP ; ne garantit pas la réception en boîte |
| `failed` | Échec identifié |
| `skipped` | Destinataire devenu non éligible ou envoi ignoré |
| `uncertain` | Résultat SMTP inconnu ; ne pas renvoyer automatiquement |

Les livraisons et campagnes constituent l'historique métier. Elles ne sont pas supprimées par le nettoyage des jobs.

## 6. Guide administrateur

1. Créer une campagne dans Django Admin et choisir la langue (anglais, kinyarwanda ou bilingue) et l'audience.
2. Rédiger le sujet et le contenu. Pour une campagne bilingue, fournir manuellement les deux versions.
3. Envoyer un email de test à une adresse contrôlée et vérifier le rendu, les liens et les images.
4. Préparer la campagne et contrôler le nombre de destinataires. Une modification éditoriale peut invalider le test précédent.
5. Choisir l'action d'envoi immédiat ou de programmation, puis confirmer explicitement l'autorisation. Une campagne `ready` ne part pas seule.
6. Pour un envoi programmé, choisir une date future dans le fuseau Africa/Kigali (UTC+2).
7. Suivre les statuts de campagne et de livraison. Examiner les résultats `failed` et `uncertain` avant toute décision de renvoi.

L'autorisation exige un utilisateur staff actif, authentifié et disposant de la permission de modification. La campagne doit être préparée, testée, non déjà autorisée et contenir des livraisons en attente. Les actions d'autorisation de l'administration sont bloquées si les envois sont désactivés.

## 7. Configuration et sécurité

| Paramètre | Rôle |
|---|---|
| `NEWSLETTER_SENDING_ENABLED` | Interrupteur d'envoi ; false par défaut |
| `EMAIL_BACKEND` | Console en local, SMTP en production |
| `FRONTEND_URL` | Base des liens publics |
| `NEWSLETTER_LOGO_URL` | URL absolue du logo |
| `NEWSLETTER_MEDIA_BASE_URL` | Base des médias |
| `TIME_ZONE` | Africa/Kigali |
| `USE_TZ` | True |

Le seuil de récupération des livraisons interrompues est de 30 minutes et le délai SMTP configuré est de 30 secondes. Vérifier les noms exacts de ces paramètres dans `config/settings.py` avant modification. Les identifiants SMTP et PostgreSQL restent dans la configuration privée, jamais dans Git.

Exemple local PowerShell (ne pas utiliser la base de production) :

```powershell
$env:EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
$env:NEWSLETTER_SENDING_ENABLED = "false"
$env:FRONTEND_URL = "https://rwandafitness.com"
$env:NEWSLETTER_LOGO_URL = "https://rwandafitness.com/logo-rwandafitness-v8.png"
$env:NEWSLETTER_MEDIA_BASE_URL = "https://rwandafitness.com"
python manage.py check
python manage.py procrastinate healthchecks
```

Le changement du kill switch exige le redémarrage des processus concernés : il ne constitue pas une interruption instantanée d'une transaction SMTP déjà engagée. Ne pas utiliser le backend SMTP réel pour les tests de masse.

## 8. Worker et dispatcher

```bash
python manage.py procrastinate worker --queues newsletter --concurrency 1
```

Le dispatcher `newsletter.tasks.dispatch_newsletter_campaigns` s'exécute chaque minute et recherche jusqu'à 100 campagnes éligibles. Le job `newsletter.tasks.process_newsletter_campaign` traite jusqu'à 50 livraisons et programme la suite si nécessaire. Les verrous par campagne et les queueing locks limitent les traitements concurrents et les mises en file redondantes. Les tâches sont configurées sans retry automatique.

La réservation transactionnelle et les contrôles d'autorisation et de consentement réduisent le risque de double envoi. SMTP ne fournit cependant pas une garantie exactement-une-fois : une interruption après acceptation du message peut rendre son résultat inconnu.

## 9. Maintenance et rétention

```bash
python manage.py cleanup_newsletter_jobs --dry-run
python manage.py cleanup_newsletter_jobs --days 7
```

La commande exige PostgreSQL et une durée minimale d'un jour. Par défaut, seuls les jobs `succeeded` de la queue `newsletter` ayant au moins un événement et aucun événement datant de moins de sept jours (borne incluse) sont éligibles. Les jobs sans événement, récents, failed, cancelled, aborted, todo, doing et ceux des autres queues sont conservés.

Le dry-run utilise une requête de lecture reproduisant les critères natifs. La suppression réelle utilise `async_to_sync(app.job_manager.delete_old_jobs)` avec les statuts d'échec exclus. Les événements associés sont supprimés par la base. Les compteurs avant/après ne garantissent pas un décompte exact des suppressions en présence d'activité concurrente.

À un dispatcher par minute, environ 10 080 jobs réussis sont produits en sept jours. Un timer quotidien ajoute jusqu'à environ une journée de rétention effective. Les jobs en échec restent conservés et nécessitent une surveillance.

## 10. Procédure d'incident

### Livraison interrompue

Arrêter tous les workers newsletter, désactiver les envois et vérifier la base ciblée. La récupération ne doit pas être exécutée pendant qu'un worker peut encore envoyer.

```bash
python manage.py send_newsletters --campaign-id 8 --recover-stale --dry-run
python manage.py send_newsletters --campaign-id 8 --recover-stale --workers-stopped
```

Remplacer 8 par l'identifiant réel. La commande marque les livraisons `sending` suffisamment anciennes comme `uncertain`. Les livraisons déjà envoyées restent intactes et les `pending` peuvent être traitées après reprise. Ne pas forcer une livraison incertaine à `pending` sans investigation.

### Job Procrastinate bloqué

Après arrêt de tous les workers, ouvrir `python manage.py shell` :

```python
from asgiref.sync import async_to_sync
from procrastinate.contrib.django import app
manager = app.job_manager
jobs = list(async_to_sync(manager.get_stalled_jobs)(
    queue="newsletter", seconds_since_heartbeat=60,
))
for job in jobs:
    print(job)
```

Cette détection a été exécutée localement (0 job bloqué). La récupération automatique après crash n'est pas confirmée. Après récupération des livraisons et examen individuel du job, l'API native `async_to_sync(manager.retry_job)(job)` permet de remettre un job identifié en attente. Ne pas relancer en masse : vérifier les verrous, les éventuels jobs déjà en attente et l'état de la campagne. Cette procédure de retry reste à valider sur un véritable crash ; si elle échoue, conserver les données et investiguer avant de redémarrer.

## 11. Déploiement DigitalOcean — à réaliser

Le serveur utilise Ubuntu, PostgreSQL et systemd. Chemin backend connu : `/home/rwandafitness/rwandafitness-v2/rwandafitness-backend`. Vérifier le chemin réel du venv et la configuration du service Gunicorn avant installation.

- Fusionner la branche `repair` après revue ; sauvegarder PostgreSQL et la configuration privée.
- Mettre à jour le code, installer les dépendances du backend et appliquer les migrations (dont celles de Procrastinate).
- Vérifier `python manage.py check`, `python manage.py migrate --plan` et `python manage.py procrastinate healthchecks`.
- Installer un worker systemd dédié, avec concurrence 1 et redémarrage sur échec. Utiliser le même environnement privé que le backend.
- Installer un service oneshot de nettoyage et un timer quotidien.
- Redémarrer le backend selon la procédure habituelle ; vérifier les logs et la mémoire disponible.
- Activer les envois seulement pour une campagne contrôlée sur des adresses internes ; vérifier Brevo, les liens et les statuts. Désactiver en cas d'anomalie.

### Exemple de service worker (proposition non encore installée)

`/etc/systemd/system/rwandafitness-newsletter.service`

```ini
[Unit]
Description=RwandaFitness newsletter worker
After=network.target postgresql.service

[Service]
Type=simple
User=rwandafitness
WorkingDirectory=/home/rwandafitness/rwandafitness-v2/rwandafitness-backend
ExecStart=/home/rwandafitness/rwandafitness-v2/rwandafitness-backend/env/bin/python manage.py procrastinate worker --queues newsletter --concurrency 1
Restart=on-failure
RestartSec=10
TimeoutStopSec=120

[Install]
WantedBy=multi-user.target
```

### Exemple de service de nettoyage

`/etc/systemd/system/rwandafitness-newsletter-cleanup.service`

```ini
[Unit]
Description=RwandaFitness newsletter job retention
After=postgresql.service

[Service]
Type=oneshot
User=rwandafitness
WorkingDirectory=/home/rwandafitness/rwandafitness-v2/rwandafitness-backend
ExecStart=/home/rwandafitness/rwandafitness-v2/rwandafitness-backend/env/bin/python manage.py cleanup_newsletter_jobs --days 7
```

`/etc/systemd/system/rwandafitness-newsletter-cleanup.timer`

```ini
[Unit]
Description=Daily RwandaFitness newsletter job cleanup

[Timer]
OnCalendar=daily
Persistent=true

[Install]
WantedBy=timers.target
```

Ces exemples supposent que Django charge son fichier `.env` et que le venv est situé dans `rwandafitness-backend/env`. Adapter si nécessaire. Ne pas activer le worker avant la migration et la vérification du kill switch.

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now rwandafitness-newsletter.service
sudo systemctl enable --now rwandafitness-newsletter-cleanup.timer
sudo systemctl status rwandafitness-newsletter.service
sudo systemctl list-timers --all
sudo journalctl -u rwandafitness-newsletter.service -n 100 --no-pager
sudo journalctl -u rwandafitness-newsletter-cleanup.service -n 50 --no-pager
```

## 12. Validation au 7 décembre 2026

| Test | Résultat |
|---|---|
| Suite Django newsletter | 102 tests réussis, 2,293 s |
| Envoi immédiat et programmé | Validé localement, console |
| Redémarrage normal | Pas de nouvel envoi dans le scénario testé |
| Campagne 6, 120 destinataires fictifs | 120 envoyés, une tentative chacun |
| Campagne 7, kill switch | 5 en attente puis 5 envoyés après réactivation |
| Campagne 8, interruption simulée | 9 envoyés, 1 incertain, aucune double tentative |
| Rétention PostgreSQL | 9 scénarios validés ; données fictives retirées |
| Queue finale | 175 jobs dispatcher + 8 jobs de traitement, tous succeeded |
| Détection de jobs bloqués | 0 |
| SMTP Brevo | Envoi manuel antérieur validé ; nouvelle chaîne worker à tester en production |
| Crash brutal réel | Reporté, non validé |
| Worker et timer systemd | À déployer |

Commande de non-régression :

```bash
python manage.py test newsletter
```

Les erreurs simulées dans les logs de tests sont attendues lorsque le résultat global est `OK`.

## 13. Limites et politique de lancement

Pas de retry automatique des résultats SMTP incertains, pas de garantie de réception en boîte, pas de suivi des ouvertures, pas de désabonnement RFC 8058 one-click implémenté. Le lien de désabonnement individuel et l'en-tête List-Unsubscribe sont prévus pour les campagnes réelles. Vérifier les obligations applicables et compléter l'adresse postale de l'expéditeur avant les campagnes commerciales publiques. La première campagne de la nouvelle architecture doit être limitée aux adresses internes.

Les fonctionnalités sont gelées pour cette version. Priorité au déploiement contrôlé et à la publication de contenu plutôt qu'à l'ajout de composants techniques.

---

**Périmètre de cette documentation :** synthèse des décisions, extraits de code et résultats de tests communiqués pendant le développement. Le dépôt complet et les fichiers de configuration du serveur n'ont pas été relus directement pour cette rédaction. Les exemples systemd et la procédure de retry après crash sont des propositions à vérifier lors du déploiement, non des opérations déjà validées.