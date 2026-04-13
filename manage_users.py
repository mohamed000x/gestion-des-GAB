"""
Gestion des utilisateurs — ATM Dashboard
-----------------------------------------
Utilisation :
    python manage_users.py add       → Ajouter un utilisateur
    python manage_users.py delete    → Supprimer un utilisateur
    python manage_users.py list      → Lister tous les utilisateurs
    python manage_users.py passwd    → Changer le mot de passe d'un utilisateur
"""

import json
import sys
from pathlib import Path
from werkzeug.security import generate_password_hash

USERS_FILE = "users.json"

def load():
    if not Path(USERS_FILE).exists():
        return {}
    with open(USERS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save(users):
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=2, ensure_ascii=False)
    print(f"✔  Sauvegardé dans {USERS_FILE}")

def cmd_add():
    users    = load()
    username = input("Nom d'utilisateur : ").strip()
    if not username:
        print("❌  Nom d'utilisateur vide."); return
    if username in users:
        print(f"❌  '{username}' existe déjà."); return
    password = input("Mot de passe       : ").strip()
    if len(password) < 4:
        print("❌  Mot de passe trop court (min 4 caractères)."); return
    role = input("Rôle [admin/viewer] (défaut: viewer) : ").strip().lower()
    if role not in ("admin", "viewer", ""):
        print("❌  Rôle invalide. Utiliser 'admin' ou 'viewer'."); return
    if not role:
        role = "viewer"
    users[username] = {
        "password": generate_password_hash(password),
        "role":     role,
    }
    save(users)
    print(f"✔  Utilisateur '{username}' ajouté avec le rôle '{role}'.")

def cmd_delete():
    users    = load()
    if not users:
        print("Aucun utilisateur."); return
    cmd_list()
    username = input("Nom d'utilisateur à supprimer : ").strip()
    if username not in users:
        print(f"❌  '{username}' introuvable."); return
    del users[username]
    save(users)
    print(f"✔  Utilisateur '{username}' supprimé.")

def cmd_list():
    users = load()
    if not users:
        print("Aucun utilisateur enregistré.")
        return
    print(f"\n{'Utilisateur':<20} {'Rôle':<10}")
    print("─" * 32)
    for u, data in users.items():
        print(f"{u:<20} {data.get('role','viewer'):<10}")
    print()

def cmd_passwd():
    users    = load()
    cmd_list()
    username = input("Nom d'utilisateur : ").strip()
    if username not in users:
        print(f"❌  '{username}' introuvable."); return
    password = input("Nouveau mot de passe : ").strip()
    if len(password) < 4:
        print("❌  Mot de passe trop court."); return
    users[username]["password"] = generate_password_hash(password)
    save(users)
    print(f"✔  Mot de passe de '{username}' mis à jour.")

COMMANDS = {
    "add":    cmd_add,
    "delete": cmd_delete,
    "list":   cmd_list,
    "passwd": cmd_passwd,
}

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(0)
    COMMANDS[sys.argv[1]]()
