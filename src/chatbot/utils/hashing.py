import hashlib

def calculate_sha256(content: str | bytes) -> str:
    """Calculate the SHA-256 hash of a string or bytes object."""
    if isinstance(content, str):
        content = content.encode('utf-8', errors='replace')
    return hashlib.sha256(content).hexdigest()
