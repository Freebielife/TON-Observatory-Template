"""Public catalogues. Only configured token principal counts towards the displayed amounts."""
from urllib.parse import urlencode
from urllib.error import HTTPError
from datetime import datetime

from assets import MASTER, MASTER_RAW, fetch, token_amount, DECIMALS
from scripts.project_runtime import canonical_address


def jvault_staking(now):
    seen = set()
    positions = {}
    for offset in range(0, 10000, 100):
        query = urlencode({"staked_jetton": MASTER, "include_unlisted": "true", "limit": 100, "offset": offset})
        page = fetch("/staking/pools?" + query, api="https://jvault.xyz/api/v1", attempts=1)
        pools = page["pools"]
        if not isinstance(pools, list):
            raise ValueError("Malformed JVault catalogue")
        for pool in pools:
            jetton = pool["staked_jetton"]
            address = canonical_address(pool["address"])
            if (address in seen or canonical_address(jetton["minter_address"]) != MASTER_RAW
                    or int(jetton["decimals"]) != DECIMALS):
                raise ValueError("Unexpected JVault staking pool")
            seen.add(address)
            if pool["is_inited"]:
                token_amount(str(pool["tvl"]))
                positions[address] = int(pool["tvl"])
        if len(pools) < 100:
            if page.get("total") is not None and len(seen) != int(page["total"]):
                raise ValueError("Incomplete JVault catalogue")
            return {"asOf": now, "principal": token_amount(sum(positions.values())), "positions": {k:token_amount(v) for k,v in positions.items()}, "source": "JVault"}
    raise ValueError("Incomplete JVault catalogue")


def vesting(now):
    api = "https://api.tonraffles.app"
    try:
        data = fetch("/api/v2/lock/" + MASTER, api=api, attempts=1)
    except HTTPError as error:
        if error.code != 404:
            raise
        directory = fetch("/api/v2/lock", api=api, attempts=1)
        if not isinstance(directory, list) or not directory:
            raise ValueError("Missing lock directory")
        if any(canonical_address(row["token"]["address"]) == MASTER_RAW for row in directory):
            raise ValueError("Lock detail temporarily unavailable")
        return {"asOf": now, "reserved": "0", "source": "TON Raffles"}
    if canonical_address(data["token"]["address"]) != MASTER_RAW or int(data["token"]["decimals"]) != DECIMALS:
        raise ValueError("Unexpected locked token")
    seen = set()
    total = 0
    releases = []
    for record in data["lockRecords"]:
        address = canonical_address(record["address"])
        amount = int(record["initialTokens"]) - int(record["claimedTokens"])
        if address in seen or amount < 0:
            raise ValueError("Invalid lock record")
        seen.add(address)
        value = record.get("unlockTime")
        if amount and isinstance(value, str) and "T" in value:
            date = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if date.tzinfo is not None and date.timestamp() > now:
                releases.append(int(date.timestamp()))
        total += amount
    if total != int(data["totalLockedTokens"]):
        raise ValueError("Inconsistent lock balance")
    return {"asOf": now, "reserved": token_amount(total), "source": "TON Raffles",
            "nextUnlock": min(releases, default=None)}


def raffles_staking(now):
    pools = {}
    offset = 0
    while offset < 10000:
        path = f"/api/v2/jetton/staking/new?version=4&type=active&limit=100&offset={offset}"
        page = fetch(path, api="https://api.tonraffles.app", attempts=1)
        rows = page["data"]
        total = int(page["meta"]["totalItems"] if "meta" in page else page["total"])
        if not isinstance(rows, list) or (not rows and offset < total):
            raise ValueError("Incomplete TON Raffles staking directory")
        for row in rows:
            address = canonical_address(row["address"])
            if address in pools:
                raise ValueError("Duplicate TON Raffles staking pool")
            pools[address] = 0
            if row["is_active"] and canonical_address(row["stake_jetton"]["address"]) == MASTER_RAW:
                if int(row["stake_jetton"]["decimals"]) != DECIMALS:
                    raise ValueError("Unexpected token precision")
                for plan in row["contractData"]["options"]:
                    token_amount(str(plan["total"]))
                    pools[address] += int(plan["total"])
        offset += len(rows)
        if offset == total:
            return {"asOf": now, "principal": token_amount(sum(pools.values())), "positions": {k:token_amount(v) for k,v in pools.items() if v}, "source": "TON Raffles"}
        if offset > total:
            raise ValueError("Inconsistent TON Raffles pagination")
    raise ValueError("Incomplete TON Raffles staking directory")


def staking(now, previous=None):
    from decimal import Decimal
    sources = dict((previous or {}).get("sources", {}))
    failed = []
    for name, reader in (("JVault", jvault_staking), ("TON Raffles", raffles_staking)):
        try:
            sources[name] = reader(now)
        except (OSError, ValueError, KeyError, TypeError):
            failed.append(name)
    if len(failed) == 2:
        raise ValueError("Staking sources unavailable")
    visible = [s for s in sources.values() if Decimal(s["principal"]) > 0]
    unique = {}
    for source in visible:
        positions = source.get('positions')
        if positions is None:
            if len(visible)>1:
                raise ValueError('Cannot deduplicate staking sources without pool identities')
            unique[source['source']] = Decimal(source['principal'])
            continue
        for address, amount in positions.items():
            units = Decimal(amount)
            if address in unique and unique[address] != units:
                raise ValueError('Overlapping staking source balances disagree')
            unique[address] = units
    return {"asOf": now, "principal": str(sum(unique.values())),
            "sources": sources, "source": " + ".join(s["source"] for s in visible),
            "proofAsOf": min((s["asOf"] for s in visible), default=now), "failed": failed}
