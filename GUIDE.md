# ⚽ Football But Imminent Bot — Guide d'installation

---

## Ce dont tu as besoin (tu les as déjà ✅)
- Ta clé API-Football (api-sports.io)
- Ton token Telegram (@BotFather)
- Ton Chat ID Telegram (@userinfobot)

---

## Étape 1 — Installe Python

**Windows :**
1. Va sur https://python.org/downloads
2. Télécharge la dernière version
3. ⚠️ Coche **"Add Python to PATH"** pendant l'installation

**Mac :**  Ouvre le Terminal → `brew install python3`

**Linux :** `sudo apt install python3 python3-pip`

---

## Étape 2 — Installe la librairie nécessaire

Ouvre un terminal dans le dossier du bot et tape :

```
pip install requests
```

---

## Étape 3 — Remplis config.json

Ouvre le fichier `config.json` et remplace les 3 valeurs :

```json
"api_key":         "ta_clé_api_football",
"telegram_token":  "ton_token_telegram",
"telegram_chat_id": "ton_chat_id"
```

---

## Étape 4 — Lance le bot

```
python bot.py
```

Tu verras dans le terminal :
```
[14:32:01] ⚽ Football But Imminent Bot — Démarrage
[14:32:01] 🔄 Matchs en direct...
[14:32:03]    6 match(s) trouvé(s)
[14:32:03]   🔍 Manchester City vs Arsenal (Premier League, 67')
[14:32:05]   🔥 BUT IMMINENT : Manchester City (4/5)
[14:32:06]   ✅ Alerte envoyée !
```

Et sur Telegram tu reçois instantanément :
```
🔥🔥 BUT IMMINENT — 67' 🔥🔥

🏆 Premier League (England)
⚽ Manchester City 1 — 0 Arsenal

🎯 Manchester City attaque fort (4/5 critères)

✅ xG total : 1.58
✅ Montée xG : +0.41 en 90s
✅ Tirs cadrés : 6
❌ Possession : 54%
✅ Corners récents : 3 (10 dernières min)

📊 Tirs total : 12 | Attaques dan. : 28

💰 Mise maintenant sur prochain but !
```

---

## Comprendre les critères (5 au total)

| Critère | Seuil défaut | Signification |
|---|---|---|
| xG total | ≥ 1.2 | L'équipe crée beaucoup d'occasions de qualité |
| Montée xG | +0.3 en 90s | Les occasions s'accélèrent vite |
| Tirs cadrés | ≥ 4 | Elle cadre beaucoup de tirs |
| Possession | ≥ 58% | Elle domine le ballon |
| Corners récents | ≥ 2 en 10 min | Elle pousse fort en ce moment |

Une alerte part quand **3 critères sur 5** sont dépassés simultanément.

---

## Ajuster les seuils selon ta stratégie

**Plus d'alertes (stratégie aggressive) :**
```json
"score_alerte_min": 2,
"xg_min": 0.9,
"tirs_cadres_min": 3
```

**Alertes rares mais très fiables :**
```json
"score_alerte_min": 4,
"xg_min": 1.5,
"tirs_cadres_min": 5
```

---

## Laisser tourner le bot en permanence

**Windows :** Double-clique sur `bot.py` ou utilise le Planificateur de tâches

**Mac/Linux :**
```bash
screen -S footbot
python bot.py
# Ctrl+A puis D pour détacher
```

**Solution pro (VPS) :** Loue un serveur à 2€/mois (OVH, Hostinger) — le bot tourne 24h/24

---

## Arrêter le bot

Dans le terminal : `Ctrl + C`

---

⚠️ Ces alertes sont des indicateurs statistiques, pas des garanties. Parie de façon responsable.
