#!/usr/bin/env python3
"""mybox 自用源：整合长期维护上游单仓，验活去重，生成单仓多站 config.json。
每 12 小时由 GitHub Actions 运行：失效站清除、新站同步，地址不变。
"""
import concurrent.futures
import json
import re
import urllib.request
from datetime import datetime, timezone, timedelta

UPSTREAMS = {
    "feimao": "https://6296.kstore.vip/facat.json",
    "wangerxiao": "https://d.kstore.dev/download/9280/wex.json",
    "laoliubei": "https://raw.liucn.cc/box/m.json",
    "xiaoma": "https://szyyds.cn/tv/x.json",
    "xiaohz": "http://xhztv.top/xhz",
    "citong": "https://www.cttv.vip/ys/json/ctys.json",
    # 饭太硬排除：接口有软件包名白名单校验，mybox(com.mengwei.mybox) 非白名单可能崩溃
}
# 肥猫 spider JAR 为基座，只收其自有 csp 站（跨仓 csp 类不在同一 JAR 内，不混收）
FEIMAO_KEEP = [
    "豆瓣", "豆瓣预告", "csp_FeiMaoUC", "csp_Duopan", "潮流", "肥猫", "干饭",
    "光盘", "行动", "再来", "一碗", "韩圈", "一起", "咕噜", "蔬菜",
    "csp_Jpys", "荐片", "csp_SaoHuo", "csp_Gz360", "csp_SP360", "csp_Bili",
    "csp_Dm84", "方舟", "番薯", "米搜", "csp_PanSearch",
]
MAX_CAIJI = 24
LIVE_URL = "https://cdn.jsdelivr.net/gh/mengkings/live-tv@main/live.txt"
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 9; TV)"}


def fetch(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=timeout).read()


def parse_config(raw):
    txt = raw.decode("utf-8", "ignore").lstrip("\ufeff")
    txt = "\n".join(l for l in txt.splitlines() if not l.strip().startswith("//"))
    # 饭太硬等返回加密/混淆文本时 json 解析失败，调用方跳过
    return json.loads(txt)


def probe_caiji(item):
    api, site = item
    url = api + ("&ac=list" if "?" in api else "?ac=list")
    try:
        data = fetch(url, timeout=10)[:200000].decode("utf-8", "ignore")
        ok = ("vod_name" in data) or ("<rss" in data) or ('"class"' in data)
        return api, site, ok
    except Exception:
        return api, site, False


def clean_name(name):
    name = re.sub(r"[^\w\u4e00-\u9fff┃|· ]", "", str(name)).strip()
    return name or "采集站"


def main():
    status = {"updated": datetime.now(timezone(timedelta(hours=8))).isoformat(),
              "upstreams": {}, "removed": [], "sites": 0}
    configs = {}
    for name, url in UPSTREAMS.items():
        try:
            configs[name] = parse_config(fetch(url))
            status["upstreams"][name] = {"ok": True, "sites": len(configs[name].get("sites", []))}
        except Exception as e:
            status["upstreams"][name] = {"ok": False, "error": str(e)[:120]}

    if "feimao" not in configs:
        raise SystemExit("feimao upstream unavailable, keep previous config")

    feimao = configs["feimao"]
    sites, seen_key, seen_api = [], set(), set()
    by_key = {s.get("key"): s for s in feimao.get("sites", [])}
    for key in FEIMAO_KEEP:
        s = by_key.get(key)
        if not s:
            status["removed"].append(key)
            continue
        s = dict(s)
        s["name"] = "豆瓣┃荐片" if key == "豆瓣" else clean_name(s.get("name", key))
        sites.append(s)
        seen_key.add(key)

    # 采集站 type0/1：跨仓收集、按 api 去重、验活后收
    cands = {}
    for name in ("xiaoma", "citong", "laoliubei"):
        for s in configs.get(name, {}).get("sites", []):
            api = s.get("api")
            if s.get("type") in (0, 1) and isinstance(api, str) and api.startswith("http"):
                if "index.js" in api or api.endswith(".md5"):
                    continue
                cands.setdefault(api.rstrip("/"), s)
    with concurrent.futures.ThreadPoolExecutor(16) as ex:
        results = list(ex.map(probe_caiji, list(cands.items())))
    alive = [(api, s) for api, s, ok in results if ok]
    dead = [s.get("name") for api, s, ok in results if not ok]
    status["removed"] += [str(d) for d in dead]
    for api, s in alive[:MAX_CAIJI]:
        key = "cj_" + re.sub(r"\W", "", api.split("/")[2])[:24]
        if key in seen_key or api in seen_api:
            continue
        seen_key.add(key)
        seen_api.add(api)
        sites.append({
            "key": key,
            "name": clean_name(s.get("name", key)) + "┃采集",
            "type": 1,
            "api": api,
            "searchable": 1, "quickSearch": 1, "filterable": 1,
            "categories": s.get("categories", []),
        })

    config = {
        "spider": feimao.get("spider", ""),
        "wallpaper": feimao.get("wallpaper", ""),
        "sites": sites,
        "lives": [{
            "name": "孟伟直播",
            "type": 0,
            "url": LIVE_URL,
            "playerType": 1,
            "epg": "https://epg.112114.xyz/?ch={name}&date={date}",
            "logo": "https://epg.112114.xyz/logo/{name}.png",
        }],
        "parses": feimao.get("parses", []),
        "doh": feimao.get("doh", []),
        "ads": feimao.get("ads", []),
    }
    status["sites"] = len(sites)
    status["caiji_alive"] = len(alive)
    with open("config.json", "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=1)
    with open("status.json", "w", encoding="utf-8") as f:
        json.dump(status, f, ensure_ascii=False, indent=1)
    print(json.dumps(status, ensure_ascii=False))


if __name__ == "__main__":
    main()
