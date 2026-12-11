"""Assistant settings: backend choice, model and the Anthropic API key,
entered from the UI (Assistant IA ▸ ⚙ Réglages) instead of an
environment variable.

Where the key lives
    A small JSON file OUTSIDE the project database, so exporting or
    sharing ``electra.sqlite`` / a ``.qet`` never carries the key:
      Windows : %APPDATA%\\Electra\\assistant.json
      others  : $XDG_CONFIG_HOME/electra/assistant.json (~/.config/...)
      override: ELECTRA_CONFIG_DIR (tests, portable installs)
    On Windows the key is encrypted with DPAPI (CryptProtectData, stdlib
    ctypes): only the same Windows user on the same machine can decrypt
    it. Elsewhere it is stored as-is in a file readable by its owner only
    (chmod 600) -- stated in the UI, not hidden.

What never happens
    The key is never returned by the API, never logged, never written to
    the database or to a project file. The API only reports whether a key
    is configured and where it comes from (settings / environment).

Precedence
    key     : settings > ANTHROPIC_API_KEY
    model   : settings > ELECTRA_LLM_MODEL > default
    backend : settings (claude|offline) > ELECTRA_ASSISTANT_BACKEND > auto
              (auto = Claude when a key is available, otherwise offline)
"""

from __future__ import annotations

import base64
import json
import os
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional

DEFAULT_MODEL = "claude-sonnet-5-5"
BACKENDS = ("auto", "claude", "litellm", "offline")
WHISPER_APIS = ("openai", "whispercpp")  # POST /v1/audio/transcriptions | POST /inference
DEFAULT_WHISPER_MODEL = "whisper-1"
_LOCK = threading.Lock()


# ------------------------------------------------------------ location


def config_dir() -> Path:
    if os.environ.get("ELECTRA_CONFIG_DIR"):
        return Path(os.environ["ELECTRA_CONFIG_DIR"])
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "Electra"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "electra"


def config_path() -> Path:
    return config_dir() / "assistant.json"


# ------------------------------------------------------------ protection


def _dpapi(data: bytes, protect: bool) -> bytes:
    import ctypes
    from ctypes import wintypes

    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    fn = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    fn.argtypes = [ctypes.POINTER(DATA_BLOB), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                   ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(DATA_BLOB)]
    fn.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p

    buf = ctypes.create_string_buffer(data, len(data))
    blob_in = DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    blob_out = DATA_BLOB()
    CRYPTPROTECT_UI_FORBIDDEN = 0x1
    description = ctypes.c_wchar_p("Electra Anthropic API key") if protect else None
    if not fn(ctypes.byref(blob_in), description, None, None, None, CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(blob_out)):
        raise OSError(f"DPAPI {'protect' if protect else 'unprotect'} failed (error {ctypes.GetLastError()})")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(blob_out.pbData, ctypes.c_void_p))


def _protect(key: str) -> dict:
    if sys.platform == "win32":
        return {"protection": "dpapi", "api_key": base64.b64encode(_dpapi(key.encode("utf-8"), True)).decode("ascii")}
    return {"protection": "file", "api_key": key}


def _protect_checked(secret: str, what: str) -> dict:
    """Protect, then read back: a secret that cannot be decrypted again (DPAPI
    profile problem, roaming profile, service account...) must fail loudly at
    save time instead of silently vanishing at the next start."""
    entry = _protect(secret)
    if _unprotect(entry) != secret:
        raise OSError(f"{what} chiffré(e) mais illisible en relecture (protection {entry.get('protection')}) : "
                      "rien n'a été enregistré")
    return entry


def _unprotect(entry: dict) -> Optional[str]:
    value = entry.get("api_key")
    if not value:
        return None
    if entry.get("protection") == "dpapi":
        if sys.platform != "win32":
            return None  # a DPAPI blob is only readable by the Windows user who wrote it
        try:
            return _dpapi(base64.b64decode(value), False).decode("utf-8")
        except (OSError, ValueError):
            return None  # other user / other machine / corrupted: behave as "no key"
    return value


# ------------------------------------------------------------ read / write


def clean_key(key: Optional[str]) -> str:
    """Spaces, newlines and the quotes cmd.exe keeps with `set VAR="..."`."""
    return (key or "").strip().strip('"').strip("'").strip()


def key_problem(key: str) -> Optional[str]:
    """Why a (cleaned) key cannot be valid, or None. Checked before any use:
    a non-ASCII character cannot even be sent in an HTTP header."""
    if not key:
        return "clé vide"
    if any(c.isspace() for c in key):
        return "la clé contient des espaces ou des retours à la ligne"
    if any(not (0x21 <= ord(c) <= 0x7E) for c in key):
        return ("la clé contient des caractères non standard (tiret long, espace insécable, guillemet "
                "typographique…) : recopiez-la depuis sa console d'origine")
    if len(key) > 512:
        return "la clé est trop longue"
    return None


def _read() -> dict:
    try:
        return json.loads(config_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write(data: dict) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    try:
        tmp.unlink()  # a leftover temp file would keep its old (maybe wider) mode
    except OSError:
        pass
    # created owner-only from the start: the secret is never readable by others, not even briefly
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps(data, indent=2))
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)


def update(api_key: Optional[str] = None, clear_key: bool = False, model: Optional[str] = None,
           backend: Optional[str] = None) -> None:
    """api_key=None keeps the stored key; clear_key=True removes it."""
    if backend is not None and backend not in BACKENDS:
        raise ValueError(f"backend must be one of {', '.join(BACKENDS)}")
    if model is not None and (not isinstance(model, str) or len(model) > 100 or any(c.isspace() for c in model.strip())):
        raise ValueError("invalid model name")
    with _LOCK:
        data = _read()
        if clear_key:
            data.pop("key", None)
        elif api_key is not None:
            key = clean_key(api_key)
            problem = key_problem(key)
            if problem:
                raise ValueError(problem)
            data["key"] = _protect_checked(key, "la clé API")
        if model is not None:
            if model.strip():
                data["model"] = model.strip()
            else:
                data.pop("model", None)
        if backend is not None:
            data["backend"] = backend
        _write(data)


def effective() -> dict:
    """The configuration actually in force. Contains the key: server-side use only."""
    data = _read()
    stored = _unprotect(data.get("key") or {})
    env_key = clean_key(os.environ.get("ANTHROPIC_API_KEY")) or None
    key, source = (stored, "settings") if stored else (env_key, "env" if env_key else None)
    backend = data.get("backend") if data.get("backend") in ("claude", "litellm", "offline") else None
    backend = backend or (os.environ.get("ELECTRA_ASSISTANT_BACKEND") or "").lower() or "auto"
    return {
        "api_key": key,
        "key_source": source,
        "key_protection": (data.get("key") or {}).get("protection") if source == "settings" else None,
        "stored_key_unreadable": bool((data.get("key") or {}).get("api_key")) and not stored,
        "model": data.get("model") or os.environ.get("ELECTRA_LLM_MODEL") or DEFAULT_MODEL,
        "backend": backend if backend in BACKENDS else "auto",
        "backend_setting": data.get("backend", "auto"),
        "litellm": _litellm(data),
        "whisper": _whisper(data),
    }


def public_view() -> dict:
    """What the UI may see: never a key or token, not even a fragment of it."""
    e = effective()
    lite, wh = e["litellm"], e["whisper"]
    return {
        "litellm": {"url": lite["url"], "model": lite["model"], "token_configured": bool(lite["token"]),
                    "token_source": lite["token_source"], "token_unreadable": lite["token_unreadable"],
                    "configured": bool(lite["url"] and lite["model"])},
        "whisper": {"url": wh["url"], "api": wh["api"], "model": wh["model"], "language": wh["language"],
                    "token_configured": bool(wh["token"]), "configured": bool(wh["url"])},
        "key_configured": bool(e["api_key"]),
        "key_source": e["key_source"],
        "key_protection": e["key_protection"],
        "stored_key_unreadable": e["stored_key_unreadable"],
        "model": e["model"],
        "backend": e["backend_setting"],
        "config_file": str(config_path()),
        "platform_protection": "dpapi" if sys.platform == "win32" else "file",
    }


# ------------------------------------------------------------ key test


def test_key(api_key: Optional[str] = None, base_url: Optional[str] = None, timeout: float = 15.0) -> dict:
    """Validate a key with GET /v1/models (no tokens consumed)."""
    key = clean_key(api_key) if api_key else effective()["api_key"]
    if not key:
        return {"ok": False, "code": "NO_KEY", "message": "aucune clé API configurée"}
    problem = key_problem(key)
    if problem:
        return {"ok": False, "code": "MALFORMED", "message": problem}
    base = (base_url or os.environ.get("ELECTRA_LLM_BASE_URL") or "https://api.anthropic.com").rstrip("/")
    req = urllib.request.Request(base + "/v1/models?limit=1", method="GET",
                                 headers={"x-api-key": key, "anthropic-version": "2023-06-01"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp.read()
        return {"ok": True, "code": "OK", "message": "clé acceptée par l'API Anthropic"}
    except urllib.error.HTTPError as exc:
        messages = {401: "clé refusée (invalide ou révoquée)",
                    403: "clé valide mais accès refusé (droits ou crédit API de l'organisation)"}
        return {"ok": False, "code": f"HTTP_{exc.code}", "message": messages.get(exc.code, f"réponse HTTP {exc.code}")}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {"ok": False, "code": "UNREACHABLE", "message": f"API Anthropic injoignable ({exc.__class__.__name__})"}


# ================================================================ LiteLLM / Whisper (v0.3.2)
#
# LiteLLM proxy: OpenAI-compatible gateway (/v1/chat/completions, /v1/models),
# authenticated with "Authorization: Bearer <virtual key>" -- its keys start
# with "sk-" (not "sk-ant-"). Whisper server: speech-to-text for dictation,
# either OpenAI-compatible (/v1/audio/transcriptions: faster-whisper-server,
# LiteLLM itself, OpenAI) or whisper.cpp's server (/inference).
# Tokens are stored exactly like the Anthropic key (DPAPI on Windows).


def clean_url(url: Optional[str]) -> str:
    from urllib.parse import urlparse

    url = (url or "").strip().rstrip("/")
    if not url:
        return ""
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.netloc or len(url) > 500 or any(c.isspace() for c in url):
        raise ValueError(f"URL invalide : {url} (attendu http(s)://hôte[:port][/chemin])")
    return url


def _check_name(value, what):
    if value is not None and (not isinstance(value, str) or len(value) > 200 or any(c.isspace() for c in value.strip())):
        raise ValueError(f"{what} invalide")


def _litellm(data: dict) -> dict:
    d = data.get("litellm") or {}
    stored = _unprotect(d.get("token") or {})
    env = clean_key(os.environ.get("ELECTRA_LITELLM_TOKEN")) or None
    return {
        "url": d.get("url") or os.environ.get("ELECTRA_LITELLM_URL") or "",
        "model": d.get("model") or os.environ.get("ELECTRA_LITELLM_MODEL") or "",
        "token": stored or env,
        "token_source": "settings" if stored else ("env" if env else None),
        "token_unreadable": bool((d.get("token") or {}).get("api_key")) and not stored,
    }


def _whisper(data: dict) -> dict:
    d = data.get("whisper") or {}
    return {
        "url": d.get("url") or os.environ.get("ELECTRA_WHISPER_URL") or "",
        "api": d.get("api") if d.get("api") in WHISPER_APIS else "openai",
        "model": d.get("model") or DEFAULT_WHISPER_MODEL,
        # "auto" = the server detects the spoken language (dictate in French, English...).
        # Before v0.3.8 the UI always saved its default "fr": that value counts as auto.
        "language": _whisper_language(d),
        "token": _unprotect(d.get("token") or {}) or clean_key(os.environ.get("ELECTRA_WHISPER_TOKEN")) or None,
    }


def _set_token(section: dict, token, clear):
    if clear:
        section.pop("token", None)
    elif token:
        t = clean_key(token)
        problem = key_problem(t)
        if problem:
            raise ValueError(problem.replace("la clé", "le jeton"))
        section["token"] = _protect_checked(t, "le jeton")


def update_litellm(url=None, token=None, clear_token=False, model=None) -> None:
    """None = unchanged; "" clears url / model."""
    _check_name(model, "nom de modèle LiteLLM")
    with _LOCK:
        data = _read()
        sec = dict(data.get("litellm") or {})
        if url is not None:
            u = clean_url(url)
            if u != (sec.get("url") or "") and not token:
                sec.pop("token", None)  # a saved token is never sent to a new address
            sec["url"] = u
        if model is not None:
            sec["model"] = model.strip()
        _set_token(sec, token, clear_token)
        data["litellm"] = {k: v for k, v in sec.items() if v}
        _write(data)


def _whisper_language(d: dict) -> str:
    lang = (d.get("language") or "").strip()
    if not lang or (lang == "fr" and not d.get("language_set")):
        return "auto"
    return lang


def update_whisper(url=None, api=None, token=None, clear_token=False, model=None, language=None) -> None:
    if api is not None and api not in WHISPER_APIS:
        raise ValueError(f"type d'API Whisper : {', '.join(WHISPER_APIS)}")
    _check_name(model, "nom de modèle Whisper")
    if language is not None and (len(language.strip()) > 10 or not language.strip().replace("-", "").isalpha()) and language.strip():
        raise ValueError("langue invalide (ex. fr, en)")
    with _LOCK:
        data = _read()
        sec = dict(data.get("whisper") or {})
        if url is not None:
            u = clean_url(url)
            if u != (sec.get("url") or "") and not token:
                sec.pop("token", None)  # a saved token is never sent to a new address
            sec["url"] = u
        for k, v in (("api", api), ("model", model), ("language", language)):
            if v is not None:
                sec[k] = v.strip()
        if language is not None:
            sec["language_set"] = True  # an explicit choice (including "auto")
        _set_token(sec, token, clear_token)
        data["whisper"] = {k: v for k, v in sec.items() if v}
        _write(data)


def _same_url(url) -> str:
    """A saved / environment URL in clean_url's normal form ("" when unusable)."""
    try:
        return clean_url(url)
    except ValueError:
        return ""


def _is_internal_host(host: Optional[str]) -> bool:
    """True when every address of `host` is private / loopback / link-local:
    a corporate (cloud) web proxy cannot reach such a host."""
    import ipaddress
    import socket

    if not host:
        return False
    try:
        addrs = {info[4][0] for info in socket.getaddrinfo(host, None)}
    except (OSError, UnicodeError):
        return False
    try:
        ips = [ipaddress.ip_address(a.split("%")[0]) for a in addrs]
    except ValueError:
        return False
    return bool(ips) and all(ip.is_private or ip.is_loopback or ip.is_link_local for ip in ips)


_DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http_open(req: urllib.request.Request, timeout: float):
    """urlopen for the self-hosted services (LiteLLM, Whisper). HTTP(S)_PROXY
    variables often point at a cloud web filter (Forcepoint...) that cannot
    reach an internal host: such hosts are contacted directly, as a
    browser's PAC file would do. Public hosts keep the configured proxy."""
    from urllib.parse import urlparse

    if _is_internal_host(urlparse(req.full_url).hostname):
        return _DIRECT.open(req, timeout=timeout)
    return urllib.request.urlopen(req, timeout=timeout)


def _proxy_block(exc) -> bool:
    """An HTML error page instead of the JSON of the service: a proxy / web filter answered."""
    return "html" in (exc.headers.get("Content-Type") or "").lower() if exc.headers else False


def litellm_endpoint(base: str, path: str) -> str:
    """LiteLLM answers on /v1/... and /...; accept a base given with or without /v1."""
    base = base.rstrip("/")
    return base + (path if base.endswith("/v1") else "/v1" + path)


def _http_error(exc, what):
    if exc.code in (403, 407, 502, 503) and _proxy_block(exc):
        return {"ok": False, "code": "PROXY_BLOCKED",
                "message": f"{what} : requête bloquée par un proxy ou filtre web (HTTP {exc.code}, page HTML reçue) : "
                           "vérifiez les variables HTTPS_PROXY / NO_PROXY ou la connexion VPN"}
    messages = {401: f"{what} : jeton refusé (invalide, expiré ou révoqué)",
                403: f"{what} : accès refusé (droits du jeton sur ce modèle ?)",
                404: f"{what} : adresse introuvable (vérifiez l'URL et le chemin)"}
    return {"ok": False, "code": f"HTTP_{exc.code}", "message": messages.get(exc.code, f"{what} : réponse HTTP {exc.code}")}


def test_litellm(url=None, token=None, model=None, timeout: float = 15.0) -> dict:
    """GET /v1/models on the proxy: checks URL + token, and that the model is served."""
    conf = effective()["litellm"]
    try:
        url = clean_url(url) if url else conf["url"]
    except ValueError as exc:
        return {"ok": False, "code": "BAD_URL", "message": str(exc)}
    # the saved token only goes to the saved address: another URL must come with its own token
    token = clean_key(token) if token else (conf["token"] if url == _same_url(conf["url"]) else None)
    model = (model or conf["model"] or "").strip()
    if not url:
        return {"ok": False, "code": "NO_URL", "message": "aucune URL LiteLLM configurée"}
    if token and key_problem(token):
        return {"ok": False, "code": "MALFORMED", "message": key_problem(token).replace("la clé", "le jeton")}
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    req = urllib.request.Request(litellm_endpoint(url, "/models"), headers=headers, method="GET")
    try:
        with http_open(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        return _http_error(exc, "LiteLLM")
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        return {"ok": False, "code": "UNREACHABLE", "message": f"LiteLLM injoignable ({exc.__class__.__name__})"}
    ids = [m.get("id") for m in body.get("data", []) if isinstance(m, dict)]
    if model and ids and model not in ids:
        return {"ok": False, "code": "UNKNOWN_MODEL", "models": ids[:50],
                "message": f"jeton accepté, mais le modèle « {model} » n'est pas servi par ce proxy"}
    return {"ok": True, "code": "OK", "models": ids[:50],
            "message": f"LiteLLM joignable, jeton accepté ({len(ids)} modèle(s) disponible(s))"}


def _silent_wav(seconds: float = 0.5, rate: int = 16000) -> bytes:
    import struct

    n = int(seconds * rate)
    data = b"\x00\x00" * n
    return (b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16)
            + b"data" + struct.pack("<I", len(data)) + data)


def transcribe(audio: bytes, content_type: str = "audio/wav", conf: Optional[dict] = None, timeout: float = 120.0) -> dict:
    """Forward recorded audio to the Whisper server -> {"ok", "text"} or an error."""
    conf = conf or effective()["whisper"]
    if not conf["url"]:
        return {"ok": False, "code": "NO_URL", "message": "aucun serveur Whisper configuré"}
    if not audio:
        return {"ok": False, "code": "EMPTY", "message": "enregistrement vide"}
    import uuid as _uuid

    boundary = "----electra" + _uuid.uuid4().hex
    ext = {"audio/wav": "wav", "audio/x-wav": "wav", "audio/webm": "webm", "audio/ogg": "ogg", "audio/mpeg": "mp3"}.get(
        content_type.split(";")[0].strip().lower(), "wav")
    fields = {"response_format": "json", "temperature": "0"}
    if conf["api"] == "openai":
        fields["model"] = conf["model"]
    lang = (conf.get("language") or "auto").strip()
    if lang != "auto":
        fields["language"] = lang
    elif conf["api"] != "openai":
        fields["language"] = "auto"  # whisper.cpp server: explicit auto-detection
    parts = []
    for k, v in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="dictee.{ext}"\r\n'
                 f"Content-Type: {content_type}\r\n\r\n".encode() + audio + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    base = conf["url"].rstrip("/")
    if conf["api"] == "whispercpp":
        endpoint = base if base.endswith("/inference") else base + "/inference"
    else:
        endpoint = base if base.endswith("/audio/transcriptions") else litellm_endpoint(base, "/audio/transcriptions")
    headers = {"Content-Type": f"multipart/form-data; boundary={boundary}"}
    if conf.get("token"):
        headers["Authorization"] = f"Bearer {conf['token']}"
    req = urllib.request.Request(endpoint, data=b"".join(parts), headers=headers, method="POST")
    try:
        with http_open(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return _http_error(exc, "Whisper")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {"ok": False, "code": "UNREACHABLE", "message": f"serveur Whisper injoignable ({exc.__class__.__name__})"}
    try:
        text = json.loads(raw).get("text", "")
    except (ValueError, AttributeError):
        text = raw  # some servers answer plain text
    return {"ok": True, "code": "OK", "text": (text or "").strip()}


def test_whisper(url=None, api=None, token=None, model=None, language=None) -> dict:
    conf = dict(effective()["whisper"])
    try:
        if url:
            new_url = clean_url(url)
            if new_url != _same_url(conf["url"]) and not token:
                conf["token"] = None  # the saved token only goes to the saved address
            conf["url"] = new_url
    except ValueError as exc:
        return {"ok": False, "code": "BAD_URL", "message": str(exc)}
    if api in WHISPER_APIS:
        conf["api"] = api
    if token:
        conf["token"] = clean_key(token)
    if model:
        conf["model"] = model.strip()
    if language:
        conf["language"] = language.strip()
    r = transcribe(_silent_wav(), "audio/wav", conf, timeout=30.0)
    if r["ok"]:
        r["message"] = "serveur Whisper joignable (test sur 0,5 s de silence)"
    return r
