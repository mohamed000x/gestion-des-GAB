# Tableau de bord ATM — Guide d'installation complet

## Structure des fichiers

```
atm_dashboard/
├── app.py              ← Application principale Flask
├── manage_users.py     ← Gestion des utilisateurs (CLI)
├── requirements.txt    ← Dépendances Python
├── users.json          ← Créé automatiquement après manage_users.py
└── atm-journals/       ← Dossier de stockage des journaux ATM
    ├── ATM-01/
    │   └── 2026-04-09/
    │       └── journal.txt
    ├── ATM-02/
    └── ATM-03/
```

---

## ÉTAPE 1 — Prérequis

Vérifier que Python 3.8+ est installé :
```bash
python --version
```

---

## ÉTAPE 2 — Installer les dépendances

```bash
pip install -r requirements.txt
```

Ou manuellement :
```bash
pip install flask flask-login werkzeug
```

---

## ÉTAPE 3 — Créer le premier utilisateur admin

```bash
python manage_users.py add
```

Exemple de session :
```
Nom d'utilisateur : admin
Mot de passe       : monMotDePasse123
Rôle [admin/viewer] (défaut: viewer) : admin
✔  Utilisateur 'admin' ajouté avec le rôle 'admin'.
```

---

## ÉTAPE 4 — Configurer les IPs des ATM

Dans `app.py`, modifier le dictionnaire `ATM_IP_MAP` :

```python
ATM_IP_MAP = {
    "ATM-01": "192.168.1.101",   # Remplacer par vos vraies IPs
    "ATM-02": "192.168.1.102",
    "ATM-03": "192.168.1.103",
}
```

Les noms des clés doivent correspondre **exactement** aux noms des dossiers dans `atm-journals/`.

---

## ÉTAPE 5 — Lancer le serveur

```bash
python app.py
```

Ouvrir dans le navigateur :
```
http://VOTRE-IP-SERVEUR:8080
```

---

## ÉTAPE 6 — Gestion des utilisateurs

### Lister les utilisateurs
```bash
python manage_users.py list
```

### Ajouter un utilisateur
```bash
python manage_users.py add
```

### Supprimer un utilisateur
```bash
python manage_users.py delete
```

### Changer un mot de passe
```bash
python manage_users.py passwd
```

---

## Rôles utilisateurs

| Rôle    | Accès dashboard | Téléchargement fichiers |
|---------|-----------------|------------------------|
| viewer  | ✔               | ✔                      |
| admin   | ✔               | ✔                      |

> Note : Pour l'instant les deux rôles ont les mêmes droits.
> Le rôle admin servira pour la prochaine version (gestion des utilisateurs depuis le dashboard).

---

## Lancer automatiquement au démarrage (Linux / systemd)

Créer le fichier `/etc/systemd/system/atm-dashboard.service` :

```ini
[Unit]
Description=ATM Dashboard
After=network.target

[Service]
User=YOUR_USER
WorkingDirectory=/chemin/vers/atm_dashboard
ExecStart=/usr/bin/python3 app.py
Restart=always

[Install]
WantedBy=multi-user.target
```

Puis :
```bash
sudo systemctl daemon-reload
sudo systemctl enable atm-dashboard
sudo systemctl start atm-dashboard
```

---

## Changer la clé secrète (IMPORTANT en production)

Dans `app.py`, ligne :
```python
SECRET_KEY = "change-this-secret-key-in-production-please"
```

Remplacer par une longue chaîne aléatoire, par exemple :
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```
# gestion-des-GAB
