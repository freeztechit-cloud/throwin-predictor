import time, os, requests, pandas as pd

LEAGUES = {"Premier League": 17}  # add later: Championship 18, Serie A 23, Serie B 53, LaLiga 8, LaLiga2 54, Ligue1 34
MAX_NEW = 40          # matches per run (keeps us gentle)
DELAY = 2.0           # seconds between requests
OUT = "data/throwins.csv"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

def get(url):
    r = requests.get(url, headers=H, timeout=20)
    if r.status_code != 200:
        print("HTTP", r.status_code, url)
        return None
    time.sleep(DELAY)
    return r.json()

def throwins(stats):
    out = {}
    for p in stats.get("statistics", []):
        for g in p.get("groups", []):
            for it in g.get("statisticsItems", []):
                if "throw" in it.get("name", "").lower():
                    out[p["period"]] = (it["homeValue"], it["awayValue"])
    return out

os.makedirs("data", exist_ok=True)
old = pd.read_csv(OUT) if os.path.exists(OUT) else pd.DataFrame()
done = set(old["match_id"]) if len(old) else set()
rows, new = [], 0

for league, tid in LEAGUES.items():
    seasons = get(f"https://api.sofascore.com/api/v1/unique-tournament/{tid}/seasons")
    if not seasons: continue
    sid = seasons["seasons"][0]["id"]  # current season
    page = 0
    while new < MAX_NEW:
        data = get(f"https://api.sofascore.com/api/v1/unique-tournament/{tid}/season/{sid}/events/last/{page}")
        if not data: break
        for e in reversed(data.get("events", [])):
            if e["status"]["type"] != "finished" or e["id"] in done: continue
            if new >= MAX_NEW: break
            s = get(f"https://api.sofascore.com/api/v1/event/{e['id']}/statistics")
            if not s: continue
            t = throwins(s)
            if "ALL" not in t: continue
            rows.append({
                "match_id": e["id"], "league": league,
                "date": pd.to_datetime(e["startTimestamp"], unit="s").date(),
                "home": e["homeTeam"]["name"], "away": e["awayTeam"]["name"],
                "home_ti_1h": t.get("1ST", (None, None))[0], "away_ti_1h": t.get("1ST", (None, None))[1],
                "home_ti_2h": t.get("2ND", (None, None))[0], "away_ti_2h": t.get("2ND", (None, None))[1],
                "home_ti_ft": t["ALL"][0], "away_ti_ft": t["ALL"][1],
            })
            new += 1
        if not data.get("hasNextPage"): break
        page += 1

if rows:
    pd.concat([old, pd.DataFrame(rows)]).to_csv(OUT, index=False)
print("Added", len(rows), "matches")
