# Tutor Exponentiel
Application Flask / SQLite. Aucun élève ou tuteur fictif préchargé.

## Démarrage local
Python 3.11+ : `pip install -r requirements.txt`.
Dans un terminal, définir les variables ADMIN_EMAIL, ADMIN_PASSWORD (mot de passe fort), SECRET_KEY (longue valeur aléatoire), puis `python app.py`. Ouvrir http://localhost:5000. Le premier démarrage crée le compte administrateur. Ne jamais partager ses identifiants.

## E-mails et déploiement
Configurer SMTP_HOST, SMTP_PORT (465 par défaut, SSL), SMTP_FROM, SMTP_USER, SMTP_PASSWORD et BASE_URL (adresse publique HTTPS). Sans SMTP, les élèves ne peuvent pas vérifier leur compte et les notifications ne partent pas. Utiliser un service SMTP autorisé par le lycée. Pour la production, utiliser `gunicorn app:app`, HTTPS=1, un disque persistant pour DATABASE et des sauvegardes. Ne pas exposer le fichier SQLite. Faire valider le traitement des données des élèves par l'établissement avant ouverture. Ajouter limitation de débit, récupération de mot de passe, expiration et renvoi des liens de vérification avant ouverture publique. Le projet n'est pas un service hébergé.

Les créneaux réservés doivent être annulés avant modification. Le tableau de bord permet d'ajouter des tuteurs et des créneaux, modifier ou fermer les créneaux libres, annuler, suivre les présences et exporter les réservations. La modification des profils tuteurs et la gestion de plusieurs administrateurs depuis l'interface restent à développer.
