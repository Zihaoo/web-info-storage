import json
import os
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.request import Request, urlopen

root = Path(__file__).resolve().parents[1] / "data/ip-brand-news"
site = "https://ip-brand-daily-radar.dazzlingfir5.chatgpt.site"
def api(route, method="GET"):
    headers = {"User-Agent": "Mozilla/5.0"}
    data = None
    if route == "translate" and method == "POST":
        headers["Content-Type"] = "application/json"
        data = b"{}"
    req = Request(site + "/api/" + route, data=data, method=method,
                  headers=headers)
    with urlopen(req, timeout=60) as response:
        return json.load(response)
def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"))+"\n")
def product_keywords(article, previous):
    supplied = article.get("productKeywords")
    if isinstance(supplied, list):
        words = (word.strip() for word in supplied if isinstance(word, str))
        return list(dict.fromkeys(word for word in words if 2 <= len(word) <= 64))[:2]
    if previous and previous.get("title") == article.get("title") and previous.get("productKeywords"):
        return previous["productKeywords"][:2]
    title = article.get("title") or ""
    work = re.search(r"《([^《》]{2,52})》", title)
    subject = work.group(1).strip() if work else next(
        (ip for ip in article.get("ips", []) if len(ip) >= 2 and ip in title and ip not in {"原创", "名人明星", "虚拟歌手"}), ""
    )
    if not subject:
        return []
    category = re.search(r"黏土人|粘土人|徽章|立牌|钥匙扣|毛绒玩偶|手办|模型|挂件|背包|卡套|抱枕|拼图", title)
    if category and category.group() not in subject:
        return [f"{subject} {category.group()}", subject]
    return [subject]


if os.environ.get("INITIAL_FEED"):
    feed = json.loads(Path(os.environ["INITIAL_FEED"]).read_text())
else:
    api("refresh", "POST")
    for _ in range(10):
        if not api("translate", "POST").get("translated"):
            break
    feed = api("feed")
if not feed.get("articles") or not isinstance(feed.get("health"), list):
    raise ValueError("Invalid feed")
latest = root / "latest.json"
old = json.loads(latest.read_text())["articles"] if latest.exists() else []
by_url = {a["url"]: a for a in old}
changed = []
for a in feed["articles"]:
    a["productKeywords"] = product_keywords(a, by_url.get(a["url"]))
    if a != by_url.get(a["url"]):
        changed.append(a)
    by_url[a["url"]] = a
now = datetime.now(timezone(timedelta(hours=8)))
stamp = now.isoformat(timespec="seconds")
daily = root / "daily" / (now.date().isoformat() + ".json")
delta = {a["url"]:a for a in json.loads(daily.read_text())["articles"]} if daily.exists() else {}
delta.update({a["url"]:a for a in changed})
meta = {"schemaVersion":1, "syncedAt":stamp, "health":feed["health"]}
save(daily, dict(meta,articles=list(delta.values())))
save(latest, dict(meta,articles=sorted(by_url.values(),key=lambda a:a["publishedAt"],reverse=True)))
