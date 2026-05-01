"""
⚽ Football Domination Bot — SMART MODE
API : sports.bzzoiro.com
Config : config.json
"""

import requests
import time
import json
from datetime import datetime, date


with open("config.json", "r", encoding="utf-8") as f:
    CONFIG = json.load(f)

API_KEY = CONFIG["api_key"]
TELEGRAM_TOKEN = CONFIG["telegram_token"]
TELEGRAM_CHAT_ID = CONFIG["telegram_chat_id"]

BASE_URL = "https://sports.bzzoiro.com/api/v2"

HEADERS = {
    "Authorization": f"Token {API_KEY}",
    "Accept": "application/json",
}

SEUILS = {
    "xg_min": CONFIG.get("xg_min", 1.2),
    "xg_spike": CONFIG.get("xg_spike", 0.3),
    "tirs_cadres_min": CONFIG.get("tirs_cadres_min", 4),
    "possession_min": CONFIG.get("possession_min", 58),
    "corners_recents": CONFIG.get("corners_recents", 2),
    "score_alerte_min": CONFIG.get("score_alerte_min", 3),
    "minute_min": CONFIG.get("minute_min", 25),
    "cooldown_sec": CONFIG.get("cooldown_sec", 600),
}

SMART = {
    "scan_interval_sec": CONFIG.get("scan_interval_sec", 600),
    "tracking_interval_sec": CONFIG.get("tracking_interval_sec", 180),
    "max_matchs_suivis": CONFIG.get("max_matchs_suivis", 3),
    "max_requetes_jour": CONFIG.get("max_requetes_jour", 90),
    "active_start_hour": CONFIG.get("active_start_hour", 11),
    "active_end_hour": CONFIG.get("active_end_hour", 23),
}

alertes_envoyees = {}
xg_precedent = {}
requete_count = 0
requete_day = date.today()


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")


def reset_requetes_si_nouveau_jour():
    global requete_count, requete_day
    if date.today() != requete_day:
        requete_day = date.today()
        requete_count = 0


def can_request():
    reset_requetes_si_nouveau_jour()
    return requete_count < SMART["max_requetes_jour"]


def api_get(path, params=None):
    global requete_count

    if not can_request():
        log("⛔ Limite quotidienne de requêtes atteinte.")
        return None

    try:
        url = f"{BASE_URL}{path}"
        r = requests.get(url, headers=HEADERS, params=params or {}, timeout=10)
        requete_count += 1

        if not r.ok:
            log(f"API HTTP {r.status_code} : {r.text[:200]}")
            return None

        return r.json()

    except Exception as e:
        log(f"Erreur API : {e}")
        return None


def safe_float(v):
    try:
        if v is None:
            return 0.0
        if isinstance(v, str):
            return float(v.replace("%", "").replace(",", ".").strip() or 0)
        return float(v)
    except Exception:
        return 0.0


def safe_int(v):
    try:
        if v is None:
            return 0
        return int(float(str(v).replace("%", "").replace(",", ".").strip()))
    except Exception:
        return 0


def get_nested(d, *keys, default=None):
    cur = d
    for key in keys:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(key)
    return cur if cur is not None else default


def extract_team_name(value, default="?"):
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return value.get("name") or value.get("short_name") or default
    return default


def extract_team_id(value, fallback):
    if isinstance(value, dict):
        return value.get("id") or fallback
    return fallback


def get_minute(match):
    candidates = [
        match.get("minute"),
        match.get("elapsed"),
        match.get("time_elapsed"),
        get_nested(match, "time", "minute"),
        get_nested(match, "status", "elapsed"),
        get_nested(match, "status", "minute"),
    ]

    for c in candidates:
        m = safe_int(c)
        if m > 0:
            return m

    return 0


def get_status_text(match):
    status = match.get("status") or match.get("state") or match.get("match_status") or ""

    if isinstance(status, dict):
        status = (
            status.get("name")
            or status.get("short")
            or status.get("type")
            or status.get("status")
            or ""
        )

    return str(status).lower()


def is_real_live(match):
    minute = get_minute(match)
    status_txt = get_status_text(match)

    mauvais_statuts = [
        "notstarted",
        "not_started",
        "scheduled",
        "fixture",
        "pre",
        "postponed",
        "cancelled",
        "canceled",
        "finished",
        "ended",
        "fulltime",
        "full_time",
        "ft",
        "afterextra",
        "after_extra",
        "after_penalties",
        "penalties",
    ]

    if any(s in status_txt for s in mauvais_statuts):
        return False

    return minute > 0


def get_score(match, side):
    return (
        match.get(f"{side}_score")
        or get_nested(match, "score", side)
        or get_nested(match, "goals", side)
        or 0
    )


def send_telegram(msg):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"

    try:
        r = requests.post(
            url,
            json={
                "chat_id": TELEGRAM_CHAT_ID,
                "text": msg,
                "parse_mode": "Markdown",
            },
            timeout=10,
        )

        if not r.ok:
            log(f"Erreur Telegram {r.status_code} : {r.text[:200]}")
            return False

        return True

    except Exception as e:
        log(f"Erreur Telegram : {e}")
        return False


def get_matchs_live():
    vrais_live = []

    for status in ["inprogress", "live", "ongoing"]:
        data = api_get("/events/", {
            "status": status,
            "limit": 100,
        })

        if not data:
            continue

        matchs = data if isinstance(data, list) else data.get("results", []) or data.get("data", [])

        for match in matchs:
            if is_real_live(match):
                vrais_live.append(match)

    uniques = {}
    for match in vrais_live:
        event_id = match.get("id") or match.get("event_id")
        if event_id:
            uniques[event_id] = match

    return list(uniques.values())


def get_detail_match(event_id):
    return api_get(f"/events/{event_id}/")


def score_interet_match(match):
    minute = get_minute(match)

    score = 0

    if minute >= SEUILS["minute_min"]:
        score += 2

    if 25 <= minute <= 85:
        score += 2

    home_score = safe_int(get_score(match, "home"))
    away_score = safe_int(get_score(match, "away"))

    if abs(home_score - away_score) <= 1:
        score += 2

    return score


def choisir_matchs_a_suivre(matchs):
    matchs = sorted(matchs, key=score_interet_match, reverse=True)
    return matchs[:SMART["max_matchs_suivis"]]


def parse_stats_list(stats_list, home_id, away_id):
    home_stats = {}
    away_stats = {}

    for item in stats_list:
        if not isinstance(item, dict):
            continue

        team = item.get("team") or item.get("team_id") or item.get("side")
        key = item.get("type") or item.get("name") or item.get("key")
        value = item.get("value")

        if not key:
            continue

        key = str(key).lower().replace(" ", "_")

        if str(team) == str(home_id) or str(team).lower() == "home":
            home_stats[key] = value
        elif str(team) == str(away_id) or str(team).lower() == "away":
            away_stats[key] = value

    return home_stats, away_stats


def parse_match(detail):
    if not detail:
        return {}

    home_team_obj = detail.get("home_team") or detail.get("home") or {}
    away_team_obj = detail.get("away_team") or detail.get("away") or {}

    home_id = detail.get("home_team_id") or extract_team_id(home_team_obj, "home")
    away_id = detail.get("away_team_id") or extract_team_id(away_team_obj, "away")

    home_name = extract_team_name(home_team_obj, "Domicile")
    away_name = extract_team_name(away_team_obj, "Extérieur")

    stats = detail.get("stats") or detail.get("statistics") or {}

    if isinstance(stats, list):
        home_stats, away_stats = parse_stats_list(stats, home_id, away_id)
    else:
        home_stats = stats.get("home") or stats.get("home_team") or detail.get("home_stats") or {}
        away_stats = stats.get("away") or stats.get("away_team") or detail.get("away_stats") or {}

    result = {}

    for is_home, tid, nom, s in [
        (True, home_id, home_name, home_stats),
        (False, away_id, away_name, away_stats),
    ]:
        prefix = "home" if is_home else "away"

        result[tid] = {
            "nom": nom,
            "possession": safe_float(
                s.get("possession")
                or s.get("ball_possession")
                or detail.get(f"{prefix}_possession")
            ),
            "tirs_total": safe_int(
                s.get("shots")
                or s.get("total_shots")
                or s.get("shots_total")
                or detail.get(f"{prefix}_shots")
            ),
            "tirs_cadres": safe_int(
                s.get("shots_on_target")
                or s.get("on_target")
                or s.get("shots_on_goal")
                or detail.get(f"{prefix}_shots_on_target")
            ),
            "corners": safe_int(
                s.get("corners")
                or s.get("corner_kicks")
                or detail.get(f"{prefix}_corners")
            ),
            "xg": safe_float(
                s.get("xg")
                or s.get("expected_goals")
                or detail.get(f"{prefix}_xg")
            ),
            "attaques_dan": safe_int(
                s.get("dangerous_attacks")
                or s.get("danger_attacks")
                or detail.get(f"{prefix}_dangerous_attacks")
            ),
        }

    return result


def corners_recents_bsd(detail, team_id, minute_actuelle, fenetre=10):
    count = 0
    incidents = detail.get("incidents") or detail.get("events") or detail.get("timeline") or []

    for inc in incidents:
        if not isinstance(inc, dict):
            continue

        typ = str(inc.get("type") or inc.get("event_type") or "").lower()

        if "corner" not in typ:
            continue

        m = safe_int(inc.get("minute") or inc.get("time") or inc.get("elapsed"))
        inc_team = inc.get("team") or inc.get("team_id") or inc.get("side")

        same_team = str(inc_team) == str(team_id) or str(inc_team).lower() == str(team_id).lower()

        if same_team and minute_actuelle - fenetre <= m <= minute_actuelle:
            count += 1

    return count


def evaluer(stats_equipes, detail, minute, event_id):
    resultats = []

    for tid, s in stats_equipes.items():
        score = 0
        criteres = {}

        criteres["xg_eleve"] = s["xg"] >= SEUILS["xg_min"]
        if criteres["xg_eleve"]:
            score += 1

        cle = f"{event_id}_{tid}"
        xg_avant = xg_precedent.get(cle, s["xg"])
        spike = round(s["xg"] - xg_avant, 2)
        xg_precedent[cle] = s["xg"]

        criteres["xg_spike"] = spike >= SEUILS["xg_spike"]
        if criteres["xg_spike"]:
            score += 1

        criteres["tirs_cadres"] = s["tirs_cadres"] >= SEUILS["tirs_cadres_min"]
        if criteres["tirs_cadres"]:
            score += 1

        criteres["possession"] = s["possession"] >= SEUILS["possession_min"]
        if criteres["possession"]:
            score += 1

        c_rec = corners_recents_bsd(detail, tid, minute)

        criteres["corners_recents"] = c_rec >= SEUILS["corners_recents"]
        if criteres["corners_recents"]:
            score += 1

        resultats.append({
            "team_id": tid,
            "nom": s["nom"],
            "score": score,
            "criteres": criteres,
            "stats": s,
            "spike_xg": spike,
            "corners_recents": c_rec,
        })

    return sorted(resultats, key=lambda x: x["score"], reverse=True)


def peut_alerter(event_id, team_id):
    key = f"{event_id}_{team_id}"

    if key not in alertes_envoyees:
        return True

    ecart = (datetime.now() - alertes_envoyees[key]).total_seconds()
    return ecart > SEUILS["cooldown_sec"]


def marquer(event_id, team_id):
    alertes_envoyees[f"{event_id}_{team_id}"] = datetime.now()


def build_message(match, res, minute):
    home = extract_team_name(match.get("home_team") or match.get("home"), "?")
    away = extract_team_name(match.get("away_team") or match.get("away"), "?")

    sh = get_score(match, "home")
    sa = get_score(match, "away")

    ligue = match.get("league") or match.get("competition") or ""
    if isinstance(ligue, dict):
        ligue = ligue.get("name", "")

    s = res["stats"]
    c = res["criteres"]

    def ligne(ok, texte):
        return f"{'✅' if ok else '❌'} {texte}"

    urgence = "🔥🔥🔥" if res["score"] >= 5 else "🔥🔥" if res["score"] == 4 else "🔥"

    return (
        f"{urgence} *ALERTE DOMINATION — {minute}'* {urgence}\n\n"
        f"🏆 {ligue}\n"
        f"⚽ *{home} {sh} — {sa} {away}*\n\n"
        f"🎯 *{res['nom']} domine* avec {res['score']}/5 critères\n\n"
        f"{ligne(c['xg_eleve'], f'xG : {s['xg']:.2f}')}\n"
        f"{ligne(c['xg_spike'], f'Montée xG : +{res['spike_xg']:.2f}')}\n"
        f"{ligne(c['tirs_cadres'], f'Tirs cadrés : {s['tirs_cadres']}')}\n"
        f"{ligne(c['possession'], f'Possession : {s['possession']:.0f}%')}\n"
        f"{ligne(c['corners_recents'], f'Corners récents : {res['corners_recents']}')}\n\n"
        f"📊 Tirs total : {s['tirs_total']}\n"
        f"⚡ Attaques dangereuses : {s['attaques_dan']}\n\n"
        f"⚠️ _Signal indicatif, pas un conseil de pari._"
    )


def analyser(match):
    event_id = match.get("id") or match.get("event_id")
    if not event_id:
        return

    minute = get_minute(match)

    home = extract_team_name(match.get("home_team") or match.get("home"), "?")
    away = extract_team_name(match.get("away_team") or match.get("away"), "?")

    log(f"  🔍 {home} vs {away} ({minute}')")

    if minute < SEUILS["minute_min"]:
        log(f"     → Trop tôt, attente {SEUILS['minute_min']}'")
        return

    detail = get_detail_match(event_id)

    if not detail:
        log("     → Pas de détails disponibles")
        return

    stats = parse_match(detail)

    if len(stats) < 2:
        log("     → Stats insuffisantes")
        return

    resultats = evaluer(stats, detail, minute, event_id)

    for res in resultats:
        if res["score"] >= SEUILS["score_alerte_min"]:
            log(f"     🔥 Alerte : {res['nom']} ({res['score']}/5)")

            if not peut_alerter(event_id, res["team_id"]):
                log("     → Cooldown actif")
                continue

            msg = build_message(match, res, minute)

            if send_telegram(msg):
                marquer(event_id, res["team_id"])
                log("     ✅ Alerte envoyée")
        else:
            log(f"     → {res['nom']} : {res['score']}/5 critères")


def periode_active():
    h = datetime.now().hour
    return SMART["active_start_hour"] <= h <= SMART["active_end_hour"]


def run():
    log("=" * 60)
    log("⚽ Football Domination Bot — SMART MODE")
    log(f"   Scan lent       : {SMART['scan_interval_sec']}s")
    log(f"   Tracking live   : {SMART['tracking_interval_sec']}s")
    log(f"   Max matchs      : {SMART['max_matchs_suivis']}")
    log(f"   Max req/jour    : {SMART['max_requetes_jour']}")
    log("=" * 60)

    send_telegram(
        "⚽ *Bot SMART démarré !*\n"
        "Je scanne lentement, puis je suis seulement les meilleurs matchs live pour économiser les requêtes."
    )

    while True:
        try:
            reset_requetes_si_nouveau_jour()

            if not periode_active():
                log("🌙 Hors période active. Pause économique.")
                time.sleep(1800)
                continue

            log("\n🔄 Scan smart des matchs live...")
            matchs_live = get_matchs_live()
            log(f"   {len(matchs_live)} vrai(s) match(s) live trouvé(s)")
            log(f"   Requêtes utilisées aujourd'hui : {requete_count}/{SMART['max_requetes_jour']}")

            if matchs_live:
                matchs_suivis = choisir_matchs_a_suivre(matchs_live)

                log(f"   🎯 {len(matchs_suivis)} match(s) suivi(s) en priorité")

                for match in matchs_suivis:
                    analyser(match)
                    time.sleep(0.5)

                prochaine_pause = SMART["tracking_interval_sec"]

            else:
                prochaine_pause = SMART["scan_interval_sec"]

        except KeyboardInterrupt:
            log("\n👋 Bot arrêté.")
            send_telegram("🛑 Bot arrêté.")
            break

        except Exception as e:
            log(f"Erreur générale : {e}")
            prochaine_pause = SMART["scan_interval_sec"]

        log(f"\n⏳ Prochain check dans {prochaine_pause}s...")
        time.sleep(prochaine_pause)


if __name__ == "__main__":
    run()