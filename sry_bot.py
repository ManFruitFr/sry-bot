"""
SRY bot — notifications TikTok + Twitch vers Discord.
Tourne gratuitement sur GitHub Actions (toutes les 10 min), aucune dépendance à installer.
"""
import json, os, re, sys, time, urllib.request, urllib.parse, urllib.error
from datetime import datetime, timezone

STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")

def env(name, default=""):
    return (os.environ.get(name) or default).strip()

TIKTOK_USER   = env("TIKTOK_USER").lstrip("@")
TWITCH_USER   = env("TWITCH_USER").lower()
HOOK_TIKTOK   = env("DISCORD_WEBHOOK_TIKTOK")
HOOK_TWITCH   = env("DISCORD_WEBHOOK_TWITCH") or HOOK_TIKTOK
TW_ID         = env("TWITCH_CLIENT_ID")
TW_SECRET     = env("TWITCH_CLIENT_SECRET")
ROLE_ID       = env("PING_ROLE_ID")
TEST          = env("TEST_MODE").lower() in ("1", "true", "yes")

def log(*a): print("[sry]", *a, flush=True)

# ---------------------------------------------------------------- http
def http(url, data=None, headers=None, method=None, timeout=20):
    h = {"User-Agent": UA}
    h.update(headers or {})
    body = None
    if data is not None:
        body = json.dumps(data).encode() if isinstance(data, (dict, list)) else data
        if isinstance(data, (dict, list)):
            h.setdefault("Content-Type", "application/json")
    req = urllib.request.Request(url, data=body, headers=h, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read().decode("utf-8", "replace")

# ---------------------------------------------------------------- state
def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_state(s):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(s, f, indent=2, sort_keys=True)
        f.write("\n")

# ---------------------------------------------------------------- discord
def ping():
    return f"<@&{ROLE_ID}> " if ROLE_ID else ""

def discord(hook, content, embeds=None):
    payload = {
        "content": content,
        "allowed_mentions": {"roles": [ROLE_ID] if ROLE_ID else []},
    }
    if embeds:
        payload["embeds"] = embeds
    for attempt in range(3):
        try:
            st, _ = http(hook + ("&" if "?" in hook else "?") + "wait=true", payload)
            log("discord ok", st)
            return True
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = float(json.loads(e.read() or b"{}").get("retry_after", 2))
                time.sleep(wait + 0.5); continue
            log("discord error", e.code, e.read()[:300])
            return False
        except Exception as e:
            log("discord error", e); time.sleep(2)
    return False

# ---------------------------------------------------------------- tiktok
def tiktok_latest_ids():
    """Retourne la liste des IDs de vidéos récentes (str). Plusieurs méthodes en secours."""
    errors = []
    # 1) API publique tikwm
    try:
        q = urllib.parse.urlencode({"unique_id": TIKTOK_USER, "count": 10, "cursor": 0})
        st, txt = http("https://www.tikwm.com/api/user/posts?" + q)
        js = json.loads(txt)
        vids = (js.get("data") or {}).get("videos") or []
        ids = [str(v.get("video_id") or v.get("id")) for v in vids if v.get("video_id") or v.get("id")]
        if ids:
            return ids, "tikwm"
        errors.append(f"tikwm: {js.get('msg') or 'vide'}")
    except Exception as e:
        errors.append(f"tikwm: {e}")
    # 2) page profil TikTok
    try:
        st, html = http(f"https://www.tiktok.com/@{TIKTOK_USER}",
                        headers={"Accept-Language": "en-US,en;q=0.9"})
        ids = re.findall(r'/@%s/video/(\d{15,22})' % re.escape(TIKTOK_USER), html, re.I)
        m = re.search(r'id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>', html, re.S)
        if m:
            ids += re.findall(r'"id":"(\d{18,22})"', m.group(1))
        ids = list(dict.fromkeys(ids))
        if ids:
            return ids, "profil"
        errors.append("profil: aucune vidéo trouvée")
    except Exception as e:
        errors.append(f"profil: {e}")
    raise RuntimeError(" | ".join(errors))

def check_tiktok(state):
    if not (TIKTOK_USER and HOOK_TIKTOK):
        log("tiktok: non configuré, ignoré"); return
    ids, src = tiktok_latest_ids()
    ids = sorted(set(ids), key=int)            # les IDs TikTok augmentent avec le temps
    latest = ids[-1]
    last = state.get("tiktok_last_id")
    log(f"tiktok ({src}): dernière vidéo {latest}, mémorisée {last}")
    if TEST:
        discord(HOOK_TIKTOK, f"🧪 test sry bot — last tiktok:\nhttps://www.tiktok.com/@{TIKTOK_USER}/video/{latest}")
        state["tiktok_last_id"] = latest; return
    if last is None:                            # 1er lancement : on mémorise sans poster
        state["tiktok_last_id"] = latest; log("tiktok: initialisé"); return
    new = [i for i in ids if int(i) > int(last)][-3:]   # max 3 d'un coup
    for vid in new:
        ok = discord(HOOK_TIKTOK, f"{ping()}new video just dropped 🎬\n"
                                  f"https://www.tiktok.com/@{TIKTOK_USER}/video/{vid}")
        if ok:
            state["tiktok_last_id"] = vid

# ---------------------------------------------------------------- twitch
def check_twitch(state):
    if not (TWITCH_USER and TW_ID and TW_SECRET and HOOK_TWITCH):
        log("twitch: non configuré, ignoré"); return
    q = urllib.parse.urlencode({"client_id": TW_ID, "client_secret": TW_SECRET,
                                "grant_type": "client_credentials"})
    _, txt = http("https://id.twitch.tv/oauth2/token?" + q, data=b"", method="POST")
    token = json.loads(txt)["access_token"]
    _, txt = http("https://api.twitch.tv/helix/streams?user_login=" + urllib.parse.quote(TWITCH_USER),
                  headers={"Client-Id": TW_ID, "Authorization": "Bearer " + token})
    streams = json.loads(txt).get("data") or []
    if not streams:
        log("twitch: hors ligne")
        state["twitch_live"] = False
        return
    s = streams[0]
    sid = s["id"]
    log(f"twitch: EN LIVE (stream {sid}), mémorisé {state.get('twitch_last_stream')}")
    if sid == state.get("twitch_last_stream") and not TEST:
        return
    url = f"https://twitch.tv/{TWITCH_USER}"
    thumb = s.get("thumbnail_url", "").replace("{width}", "1280").replace("{height}", "720")
    thumb += f"?t={int(time.time())}"
    embed = {
        "title": (s.get("title") or "live").lower()[:250],
        "url": url,
        "description": f"playing **{s.get('game_name') or 'ark: survival ascended'}**",
        "color": 0x9146FF,
        "image": {"url": thumb},
        "footer": {"text": "sry · orbit pvp · no wipe"},
    }
    prefix = "🧪 test — " if TEST else ""
    if discord(HOOK_TWITCH, f"{prefix}{ping()}sry is live 🔴 {url}", [embed]):
        state["twitch_last_stream"] = sid
        state["twitch_live"] = True

# ---------------------------------------------------------------- main
def main():
    state = load_state()
    before = json.dumps(state, sort_keys=True)
    failed = False
    for name, fn in (("tiktok", check_tiktok), ("twitch", check_twitch)):
        try:
            fn(state)
        except Exception as e:
            failed = True
            log(f"{name}: ERREUR -> {e}")
    # petit battement quotidien : garde le repo actif (GitHub coupe les crons après 60 j sans activité)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if state.get("heartbeat") != today:
        state["heartbeat"] = today
    if json.dumps(state, sort_keys=True) != before:
        save_state(state); log("état sauvegardé")
    if failed and TEST:
        sys.exit(1)

if __name__ == "__main__":
    main()
