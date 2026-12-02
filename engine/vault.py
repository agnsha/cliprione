"""API keys at rest: Windows DPAPI (tied to this Windows user), so a copied data folder does not leak them.
    lock("sk-...") -> "dpapi:<base64>";  unlock(that) -> "sk-..." """
import base64, ctypes
from ctypes import wintypes


class _Blob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _blob(b):
    buf = ctypes.create_string_buffer(b, len(b))
    return _Blob(len(b), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf


def _out(blob):
    data = ctypes.string_at(blob.pbData, blob.cbData)
    ctypes.windll.kernel32.LocalFree(blob.pbData)
    return data


def lock(text):
    if not text:
        return ""
    src, _keep = _blob(text.encode())
    dst = _Blob()
    if not ctypes.windll.crypt32.CryptProtectData(ctypes.byref(src), "cliprione", None, None, None, 0x1, ctypes.byref(dst)):
        raise OSError("Windows could not encrypt the key")
    return "dpapi:" + base64.b64encode(_out(dst)).decode()


def unlock(sealed):
    if not sealed:
        return ""
    if not sealed.startswith("dpapi:"):
        raise ValueError("not a sealed key")
    src, _keep = _blob(base64.b64decode(sealed[6:]))
    dst = _Blob()
    if not ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(src), None, None, None, None, 0x1, ctypes.byref(dst)):
        raise OSError("this key was saved by another Windows user; enter it again")
    return _out(dst).decode()


if __name__ == "__main__":
    s = lock("sk-test-123")
    assert s.startswith("dpapi:") and unlock(s) == "sk-test-123"
    print("ok")
