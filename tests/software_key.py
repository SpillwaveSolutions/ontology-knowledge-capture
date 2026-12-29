"""A software stand-in for a Touch ID key: the same key type and signature format, made with openssl.
For tests only. It can also leave the touch flag out, which a real key never does."""
import base64
import hashlib
import struct
import subprocess
from pathlib import Path

TYPE = b"sk-ecdsa-sha2-nistp256@openssh.com"
APP = b"ssh:"


def _s(b: bytes) -> bytes:
    return struct.pack(">I", len(b)) + b


class SoftwareKey:
    def __init__(self, folder: Path, name: str = "key"):
        self.pem = Path(folder) / f"{name}.pem"
        subprocess.run(["openssl", "ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", str(self.pem)], check=True)
        der = subprocess.run(["openssl", "ec", "-in", str(self.pem), "-pubout", "-outform", "DER"],
                             check=True, capture_output=True).stdout
        self.blob = _s(TYPE) + _s(b"nistp256") + _s(der[-65:]) + _s(APP)
        self.public = f"{TYPE.decode()} {base64.b64encode(self.blob).decode()}"

    def file(self, cipher: bytes = b"none", private: bytes = b"handle") -> bytes:
        """What ssh-keygen writes for a key: the public key, then a part that only ssh-keygen reads."""
        text = base64.b64encode(b"openssh-key-v1\0" + _s(cipher) + _s(b"none") + _s(b"") + struct.pack(">I", 1) + _s(self.blob) + _s(private))
        return b"-----BEGIN OPENSSH PRIVATE KEY-----\n" + text + b"\n-----END OPENSSH PRIVATE KEY-----\n"

    def sign(self, message: bytes, namespace: str = "onkc-approval-v1", flags: int = 1) -> str:
        ns = namespace.encode()
        signed = b"SSHSIG" + _s(ns) + _s(b"") + _s(b"sha512") + _s(hashlib.sha512(message).digest())
        tail = bytes([flags]) + struct.pack(">I", 1)
        der = subprocess.run(["openssl", "dgst", "-sha256", "-sign", str(self.pem)], check=True, capture_output=True,
                             input=hashlib.sha256(APP).digest() + tail + hashlib.sha256(signed).digest()).stdout
        n = der[3]
        r, s = der[4:4 + n], der[6 + n:]
        sig = _s(TYPE) + _s(_s(r) + _s(s)) + tail
        raw = b"SSHSIG" + struct.pack(">I", 1) + _s(self.blob) + _s(ns) + _s(b"") + _s(b"sha512") + _s(sig)
        text = base64.b64encode(raw).decode()
        lines = [text[i:i + 70] for i in range(0, len(text), 70)]
        return "\n".join(["-----BEGIN SSH SIGNATURE-----", *lines, "-----END SSH SIGNATURE-----", ""])
