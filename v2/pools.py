"""Daily token pool discovery. Match both workchain and jetton master."""
import json
import math
from urllib.request import Request, urlopen

from assets import MASTER, fetch
from scripts.project_runtime import canonical_address

NATIVE = "EQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAM9c"
VENUES = {"dedust": "DeDust", "stonfi": "STON.fi", "tonco": "TONCO", "mooncx": "Moon.cx"}


def normalize_venue(name):
    key = name.lower()
    for fragment, venue in (("ston.fi", "STON.fi"), ("dedust", "DeDust"),
                            ("tonco", "TONCO"), ("moon", "Moon.cx")):
        if fragment in key:
            return venue
    return name


def number(value):
    if value is None:
        return None
    value = float(value)
    if not math.isfinite(value) or value < 0:
        raise ValueError("Invalid pool quantity")
    return value


def matching(address, sides, dex, master, usd):
    sides = [{**s, "address": NATIVE if s["address"] in (None, "TON") else s["address"]} for s in sides]
    addresses = [canonical_address(s["address"]) for s in sides]
    if addresses.count(canonical_address(master)) != 1:
        return None
    other = sides[1 - addresses.index(canonical_address(master))]
    canonical_address(address)
    return {"address": address, "token": other["address"] or NATIVE,
            "symbol": other["symbol"], "dex": dex, "liquidityUsd": number(usd)}


def indexed(master):
    pairs = fetch(f"/token-pairs/v1/ton/{master}", api="https://api.dexscreener.com", attempts=1)
    if not isinstance(pairs, list):
        raise ValueError("Invalid pair list")
    rows = []
    for pair in pairs:
        if pair["chainId"] != "ton" or pair["dexId"] not in VENUES:
            continue
        sides = [pair["baseToken"], pair["quoteToken"]]
        liquidity = pair.get("liquidity") or {}
        row = matching(pair["pairAddress"], sides, VENUES[pair["dexId"]], master, liquidity.get("usd"))
        if row:
            row["source"] = "DEX Screener"
            row["reserves"] = [{"symbol": side["symbol"], "amount": number(liquidity[key])}
                               for key, side in zip(("base", "quote"), sides) if liquidity.get(key) is not None]
            url = pair.get("url", "")
            if url.startswith("https://dexscreener.com/ton/") and url.rsplit("/", 1)[1].lower() == row["address"].lower():
                row["analytics"] = url
            rows.append(row)
    return rows


def moon(master):
    payload = fetch("/v1/pools", api="https://gw.moon.cx", attempts=1)
    if payload.get("incompleteTypes") or not isinstance(payload["groups"], list):
        raise ValueError("Incomplete Moon.cx catalogue")
    rows = []
    for group in payload["groups"]:
        for pool in group["pools"]:
            sides = [pool.get(k) or group[k] for k in ("token0", "token1")]
            row = matching(pool["id"], sides, "Moon.cx", master, pool.get("tvlUsd"))
            if row:
                rows.append(row)
    return rows


def tonco(master):
    query = "{ pools { address jetton0 { address symbol } jetton1 { address symbol } } }"
    request = Request("https://indexer.tonco.io/", data=json.dumps({"query": query}).encode(),
                      headers={"Content-Type": "application/json", "Accept": "application/json"})
    with urlopen(request, timeout=15) as response:
        payload = json.load(response)
    if payload.get("errors") or not isinstance(payload["data"]["pools"], list):
        raise ValueError("Incomplete TONCO catalogue")
    rows = []
    for pool in payload["data"]["pools"]:
        row = matching(pool["address"], [pool["jetton0"], pool["jetton1"]], "TONCO", master, None)
        if row:
            rows.append(row)
    return rows


def collect(now, previous=None, master=MASTER):
    previous = previous or {}
    groups = dict(previous.get("venues", {}))
    rows = {canonical_address(p["address"]): {**p, "dex": normalize_venue(p["dex"]),
                                             "liquidityUsd": number(p.get("liquidityUsd")),
                                             "source": p.get("source", previous.get("source", "GeckoTerminal")),
                                             "asOf": p.get("asOf", previous["asOf"])}
            for p in previous.get("rows", [])}
    successes = []
    failed = []
    for source, reader, venues in (("DEX Screener", indexed, ["STON.fi", "DeDust"]),
                                   ("Moon.cx", moon, ["Moon.cx"]), ("TONCO", tonco, ["TONCO"])):
        try:
            found = reader(master)
        except (OSError, ValueError, KeyError, TypeError) as error:
            failed.append(source)
            print(source, type(error).__name__, flush=True)
            continue
        successes.append(source)
        for venue in venues:
            groups[venue] = {"asOf": now, "complete": source != "DEX Screener"}
        for pool in found:
            key = canonical_address(pool["address"])
            old = rows.get(key, {})
            if source != "DEX Screener" and old.get("asOf") == now:
                pool = {**pool, **old}
            elif pool.get("liquidityUsd") is None and old.get("liquidityUsd") is not None:
                # The discovery proves the pair exists, not that its last known
                # reserve valuation is current. Keep the older proof unchanged.
                continue
            rows[key] = {**pool, "asOf": now, "source": pool.get("source", source)}
    if not successes:
        raise ValueError("Pool sources unavailable")
    return {"asOf": now, "rows": list(rows.values()), "venues": groups, "failed": failed}
