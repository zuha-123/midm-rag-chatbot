"""Command line tasks: python manage.py <command>"""
import argparse
import getpass
import sys
from pathlib import Path

from app import backup, db, rag, security, site_sync
from app.main import initialise

def ask_password():
    password = getpass.getpass("New password (12+ chars): ")
    if password != getpass.getpass("Repeat: "):
        sys.exit("Passwords do not match")
    try:
        security.check_password_rules(password)
    except ValueError as exc:
        sys.exit(str(exc))
    return security.hasher.hash(password)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["init", "create-admin", "reset-password", "crawl", "reindex", "backup", "verify-backup", "restore", "purge", "rollback-site"])
    p.add_argument("arg", nargs="?")
    a = p.parse_args()
    if a.command == "restore":
        if not a.arg or not Path(a.arg).is_file():
            sys.exit("usage: manage.py restore <backup.db>  (stop the server first)")
        try:
            safety = backup.restore(Path(a.arg))
        except ValueError as exc:
            sys.exit(str(exc))
        print(f"Restored. Previous database saved as {safety}. Now run: python manage.py reindex")
        return
    if a.command in ("backup", "verify-backup"):
        try:
            if a.command == "backup":
                print(backup.create())
            else:
                print("OK", backup.verify(Path(a.arg or "")))
        except (ValueError, OSError) as exc:
            sys.exit(str(exc))
        return
    initialise()
    with db.SessionLocal() as s:
        if a.command in ("create-admin", "reset-password"):
            name = a.arg or input("Username: ").strip()
            user = s.query(db.AdminUser).filter_by(username=name).first()
            if a.command == "create-admin":
                if user:
                    sys.exit("User exists")
                s.add(db.AdminUser(username=name, password_hash=ask_password(), role="admin"))
            else:
                if not user:
                    sys.exit("No such user")
                user.password_hash, user.failed_logins, user.locked_until = ask_password(), 0, None
                s.query(db.AdminSession).filter_by(user_id=user.id).delete()
            s.add(db.AuditLog(user=name, action=a.command))
            s.commit()
            print("Done")
        elif a.command == "crawl":
            site_sync.sync(s)
        elif a.command == "rollback-site":
            site_sync.rollback(s)
        elif a.command == "reindex":
            print(rag.reindex(s, "cli"))
        elif a.command == "purge":
            from datetime import timedelta
            days = int(a.arg or 180)
            n = s.query(db.VisitorSession).filter(db.VisitorSession.created_at < db.now() - timedelta(days=days)).delete()
            s.commit()
            print(f"Removed {n} visitor sessions (and their chats) older than {days} days")


if __name__ == "__main__":
    main()
