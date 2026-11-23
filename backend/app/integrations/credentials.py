"""Retrieve development secrets and current-user Windows credentials."""

import ctypes
from ctypes import wintypes
from functools import cache
import os
import re


_GENERIC = 1
_PERSIST_LOCAL_MACHINE = 2
_NOT_FOUND = 1168
_MAX_BLOB_SIZE = 5 * 512
_TARGET_PREFIX = "AI Personal OS/Bailian/"


class CredentialsError(Exception):
    pass


class _Credential(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


@cache
def _credential_manager():
    if os.name != "nt":
        raise CredentialsError("此平台无法使用 Windows 凭据管理器。")
    try:
        api = ctypes.WinDLL("Advapi32.dll", use_last_error=True)
        api.CredReadW.argtypes = (
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.POINTER(ctypes.POINTER(_Credential)),
        )
        api.CredReadW.restype = wintypes.BOOL
        api.CredWriteW.argtypes = (ctypes.POINTER(_Credential), wintypes.DWORD)
        api.CredWriteW.restype = wintypes.BOOL
        api.CredDeleteW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD)
        api.CredDeleteW.restype = wintypes.BOOL
        api.CredFree.argtypes = (ctypes.c_void_p,)
        api.CredFree.restype = None
    except (OSError, AttributeError):
        raise CredentialsError("Windows 凭据管理器不可用。") from None
    return api


def _target_name(reference: str) -> str:
    if not isinstance(reference, str) or re.fullmatch(r"[A-Za-z0-9._-]{1,128}", reference) is None:
        raise CredentialsError("凭据引用格式无效。")
    return _TARGET_PREFIX + reference


class Credentials:
    def get(self, reference: str | None) -> str | None:
        if reference is None:
            return os.environ.get("DASHSCOPE_API_KEY", "").strip() or None
        target = _target_name(reference)
        api = _credential_manager()
        result = ctypes.POINTER(_Credential)()
        if not api.CredReadW(target, _GENERIC, 0, ctypes.byref(result)):
            if ctypes.get_last_error() == _NOT_FOUND:
                return None
            raise CredentialsError("无法读取 Windows 凭据。")
        credential = result.contents
        try:
            if not credential.CredentialBlobSize:
                return None
            return ctypes.string_at(
                credential.CredentialBlob, credential.CredentialBlobSize
            ).decode("ascii")
        except UnicodeError:
            raise CredentialsError("Windows 凭据格式无效。") from None
        finally:
            api.CredFree(result)

    def put(self, reference: str, secret: str) -> None:
        target = _target_name(reference)
        if not secret or len(secret) > _MAX_BLOB_SIZE or re.fullmatch(r"[!-~]+", secret) is None:
            raise CredentialsError("百炼 API Key 格式无效。")
        api = _credential_manager()
        buffer = (ctypes.c_ubyte * len(secret)).from_buffer_copy(secret.encode("ascii"))
        credential = _Credential(
            Type=_GENERIC,
            TargetName=target,
            CredentialBlobSize=len(buffer),
            CredentialBlob=buffer,
            Persist=_PERSIST_LOCAL_MACHINE,
        )
        try:
            if not api.CredWriteW(ctypes.byref(credential), 0):
                raise CredentialsError("无法保存 Windows 凭据。")
        finally:
            ctypes.memset(buffer, 0, len(buffer))

    def delete(self, reference: str) -> None:
        target = _target_name(reference)
        api = _credential_manager()
        if not api.CredDeleteW(target, _GENERIC, 0) and ctypes.get_last_error() != _NOT_FOUND:
            raise CredentialsError("无法清除 Windows 凭据。")
