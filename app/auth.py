"""Passwort-Hashes mit bcrypt.

Bis 1.32 lief das über passlib, das nicht mehr gepflegt wird und mit neueren
bcrypt-Versionen nicht mehr zusammenarbeitet. Die gespeicherten Hashes ($2b$)
bleiben gültig. bcrypt wertet nur die ersten 72 Byte aus; passlib hat längere
Passwörter stillschweigend gekürzt, bcrypt 5 lehnt sie ab. Deshalb kürzen wir
hier genauso, damit alte und neue Hashes zueinander passen."""
import bcrypt

_MAX_BYTES = 72


def _bytes(password: str) -> bytes:
    return password.encode("utf-8")[:_MAX_BYTES]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_bytes(password), bcrypt.gensalt()).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    if not password_hash:
        return False
    try:
        return bcrypt.checkpw(_bytes(password), password_hash.encode("ascii"))
    except ValueError:
        # kein gültiger bcrypt-Hash
        return False
