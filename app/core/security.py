import hashlib
import secrets


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    key = hashlib.scrypt(
        password.encode(), salt=bytes.fromhex(salt), n=2**15, r=8, p=3,
        maxmem=64 * 1024**2,
    )
    return f"{salt}:{key.hex()}"


def matches(password, stored):
    salt = stored.split(":")[0]
    return secrets.compare_digest(password_hash(password, salt), stored)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()
