"""Successful direct TON/USDT token swaps from tracked pool events."""
import re
import time
from decimal import Decimal
from urllib.parse import urlencode

from assets import MASTER_RAW, fetch, raw_address, token_amount, native_amount
from scripts.project_runtime import canonical_address

PRIMARY = __PRIMARY__
USDT = "0:b113a994b5024a16719f69139328eb759596c38a25f59028b146fecdc3621dfe"
POOLS = __POOLS__
QUOTES = __QUOTES__
TX_HASH = re.compile(r"[a-f0-9]{64}")

def dedust_ton_swap(tx, pool, kind, jetton, wallet):
    """Return the native amount recorded by the DeDust pool itself."""
    trace = fetch(f"/traces/{tx}", attempts=2)
    pool_raw = canonical_address(pool)
    stack = [trace]
    matches = []
    while stack:
        node = stack.pop()
        stack.extend(node.get("children", []))
        transaction = node["transaction"]
        if (transaction["account"]["address"] != pool_raw or not transaction["success"]
                or not TX_HASH.fullmatch(transaction["hash"])):
            continue
        for message in transaction.get("out_msgs", []):
            if message.get("decoded_op_name") != "dedust_swap" or message.get("op_code") != "0x9c610de3":
                continue
            body = message["decoded_body"]
            incoming, outgoing = ("asset_in", "asset_out") if kind == "sell" else ("asset_out", "asset_in")
            token, native = body[incoming], body[outgoing]
            if token["sum_type"] != "Jetton" or native["sum_type"] != "Native":
                continue
            address = token["jetton"]
            token_master = f'{address["workchain_id"]}:{address["address"]}'.lower()
            token_key, ton_key = ("amount_in", "amount_out") if kind == "sell" else ("amount_out", "amount_in")
            if (token_master == MASTER_RAW and body["field4"]["sender_addr"] == wallet
                    and int(body[token_key]) == int(jetton) and int(body[ton_key]) > 0):
                matches.append((body[ton_key], transaction["hash"]))
    if len(matches) != 1:
        raise ValueError(f"Expected one matching on-chain DeDust swap for {tx}")
    return matches[0]


def swap_rows(event, pool, verified=None):
    if event["in_progress"]:
        return
    dex, label = POOLS[pool]
    for action in event["actions"]:
        if action["type"] != "JettonSwap" or action["status"] != "ok":
            continue
        swap = action["JettonSwap"]
        if swap["dex"] != dex:
            continue
        source = (swap.get("jetton_master_in") or {}).get("address")
        target = (swap.get("jetton_master_out") or {}).get("address")
        if QUOTES.get(pool,"TON") == "USDT":
            if target == MASTER_RAW and source == USDT:
                kind, jetton, quote = 'buy', swap['amount_out'], swap['amount_in']
            elif source == MASTER_RAW and target == USDT:
                kind, jetton, quote = 'sell', swap['amount_in'], swap['amount_out']
            else:
                continue
            gram = None
        elif target == MASTER_RAW and source is None and swap.get("ton_in"):
            kind, jetton, gram = "buy", swap["amount_out"], swap["ton_in"]
        elif source == MASTER_RAW and target is None and swap.get("ton_out"):
            kind, jetton, gram = "sell", swap["amount_in"], swap["ton_out"]
        else:
            continue
        # The action's first underlying transaction also distinguishes actions in one trace.
        tx = action["base_transactions"][0]
        if not TX_HASH.fullmatch(tx):
            raise ValueError("Invalid swap transaction hash")
        wallet = raw_address(swap["user_wallet"]["address"])
        if dex == "dedust" and QUOTES.get(pool, "TON") == "TON":
            prior = (verified or {}).get(tx)
            if (prior and prior.get("priceSource") == "dedust_pool_event"
                    and prior["pool"] == pool and prior["kind"] == kind
                    and prior["tokenAmount"] == token_amount(jetton) and prior["wallet"] == wallet
                    and prior["time"] == int(event["timestamp"])):
                yield prior
                continue
            gram, pool_tx = dedust_ton_swap(tx, pool, kind, jetton, wallet)
        jetton = token_amount(jetton)
        quote_amount = native_amount(gram) if gram is not None else format(Decimal(int(quote)) / 1000000, '.6f')
        if jetton != "0" and float(quote_amount) > 0:
            row = {"kind": kind, "time": int(event["timestamp"]), "tx": tx,
                   "lt": str(event["lt"]), "wallet": wallet,
                   "tokenAmount": jetton, "dex": label, "pool": pool,
                   "quote": 'TON' if gram is not None else 'USDT', 'quoteAmount': quote_amount}
            if gram is not None:
                row['ton'] = quote_amount
            if dex == "dedust" and QUOTES.get(pool, "TON") == "TON":
                row.update(priceSource="dedust_pool_event", priceProof=pool_tx)
            yield row


def collect_pool(pool, start, end, max_pages, verified=None):
    rows = {}
    before = None
    for _ in range(max_pages):
        params = {"limit": 100}
        if before is not None:
            params["before_lt"] = before
        path = f"/accounts/{pool}/events?" + urlencode(params)
        page = fetch(path)
        events = page["events"]
        for event in events:
            if start <= event["timestamp"] <= end:
                for row in swap_rows(event, pool, verified):
                    rows[row["tx"]] = row
        if not events or min(e["timestamp"] for e in events) < start:
            return rows, start
        cursor = int(page["next_from"])
        if not cursor:
            return rows, start
        if before is not None and cursor >= before:
            raise ValueError("Pool event cursor did not advance")
        before = cursor
        time.sleep(1)
    raise RuntimeError(f"Pool history page limit reached: {pool}")


def collect(previous, cutoff, now, max_pages=180):
    # Bootstrap a bounded recent window; the separate backfill extends it.
    start = max(cutoff, previous["asOf"] - 6 * 3600) if previous.get("asOf") else max(cutoff, now - 86400)
    history = previous.get("rows", [])
    rows = {row["tx"]: row for row in history if cutoff <= row["time"] < start}
    verified = {row["tx"]: row for row in history if row.get("priceSource") == "dedust_pool_event"}
    coverage = dict(previous.get('coveredPools', {}))
    for pool in POOLS:
        # Newly configured pools need an independent recent window; never inherit old coverage.
        legacy = previous.get('since') if QUOTES.get(pool,"TON") != "USDT" or any(r.get('pool') == pool for r in previous.get('rows', [])) else None
        pool_start = start if pool in coverage or legacy else max(cutoff, now - 86400)
        fresh, _ = collect_pool(pool, pool_start, now, max_pages, verified)
        coverage[pool] = min(coverage.get(pool, legacy or pool_start), pool_start)
        for tx, row in fresh.items():
            if tx not in rows or pool == PRIMARY:
                rows[tx] = row
    since = max(cutoff, max(coverage.values()))
    return {"rows": sorted(rows.values(), key=lambda r: (r["time"], int(r["lt"]), r["tx"]), reverse=True),
            "since": since, "asOf": now, "coveredPools": coverage}


def rates():
    data = fetch("/coins/the-open-network/market_chart?vs_currency=usd&days=365",
                 api="https://api.coingecko.com/api/v3")
    # CoinGecko returns daily closes at UTC boundaries and a final intraday quote.
    prices = [[int(ms) // 1000, float(usd)] for ms, usd in data["prices"]]
    if len(prices) < 2 or any(not 0 < price < 1000 for _, price in prices):
        raise ValueError("Invalid TON/USD history")
    return sorted(prices)
