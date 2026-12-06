"""Size an HSM fleet for a signing workload as it migrates to post-quantum.

Each HSM is treated as `slots` parallel servers whose service rate is the
measured sign rate for that algorithm divided by slots. Requests queue across
the pool (M/M/c, Erlang C). We find the smallest HSM count that keeps
utilisation under a ceiling and the chosen percentile of queueing delay under
the latency target, then add N+k redundancy.

Post-quantum signing on today's HSMs is often 10 to 40 times slower than
ECDSA, so fleets sized for ECDSA can fall over on migration day. Hybrid
(composite) signing does both signatures, so it costs the sum of both times.
"""
import math

# public key / signature bytes, used for storage and bandwidth planning
SIZES = {"ecdsa-p256": (65, 72), "ecdsa-p384": (97, 104), "rsa-2048": (270, 256), "rsa-3072": (398, 384),
         "ed25519": (32, 64), "ml-dsa-44": (1312, 2420), "ml-dsa-65": (1952, 3309), "ml-dsa-87": (2592, 4627),
         "slh-dsa-128s": (32, 7856), "slh-dsa-128f": (32, 17088), "fn-dsa-512": (897, 666), "lms-h20": (60, 2644)}


def erlang_c(c, a):
    """Probability an arrival waits, c servers, offered load a = lambda/mu (Erlangs). Stable form."""
    if a >= c:
        return 1.0
    inv_b = 1.0                       # Erlang B via recursion, then convert
    for k in range(1, c + 1):
        inv_b = 1 + inv_b * k / a
    b = 1 / inv_b
    rho = a / c
    return b / (1 - rho + rho * b)


def wait_percentile(c, lam, mu, p):
    """Queueing delay (s) not exceeded with probability p in M/M/c."""
    if lam >= c * mu:
        return math.inf
    pw = erlang_c(c, lam / mu)
    if pw <= 1 - p:
        return 0.0
    return math.log(pw / (1 - p)) / (c * mu - lam)


def op_time(alg, rates):
    """Seconds per signature on one HSM. alg may be 'a+b' for hybrid/composite."""
    t = 0.0
    for part in alg.split("+"):
        if part not in rates:
            raise ValueError(f"no benchmark rate for {part}; add it to the benchmark file")
        t += 1.0 / rates[part]
    return t


def size_pool(workload, rates, slots=1, max_util=0.7, latency_ms=50, pct=0.99, redundancy=1, max_hsms=100000):
    """workload: list of {name, alg, peak_per_s}. Returns HSM count and metrics."""
    lam = sum(w["peak_per_s"] for w in workload)
    if lam <= 0:
        return {"hsms": redundancy, "active": 0, "lambda": 0, "utilisation": 0, "p_wait_ms": 0}
    mean_t = sum(w["peak_per_s"] * op_time(w["alg"], rates) for w in workload) / lam
    mu = 1.0 / (mean_t * slots)     # per slot
    n = max(1, math.ceil(lam * mean_t / max_util))
    while n <= max_hsms:
        c = n * slots
        util = lam / (c * mu)
        wq = wait_percentile(c, lam, mu, pct)
        if util <= max_util and (wq + mean_t) * 1000 <= latency_ms:
            return {"active": n, "hsms": n + redundancy, "lambda": lam, "mean_service_ms": mean_t * 1000,
                    "utilisation": util, "p_wait_ms": wq * 1000, "p_latency_ms": (wq + mean_t) * 1000}
        if mean_t * 1000 > latency_ms:
            raise ValueError(f"one signature takes {mean_t * 1000:.1f} ms on this HSM: latency target {latency_ms} ms is impossible")
        n += 1
    raise ValueError("more than max_hsms needed")


def plan(profile, rates, **kw):
    """profile: {"growth": 0.2, "phases": [{"name", "mix": {"ecdsa-p256": 0.5, "ml-dsa-44": 0.5}}],
    "workloads": [{"name", "peak_per_s", "keys": int}]}. Each workload is split across the phase mix."""
    out = []
    for i, ph in enumerate(profile["phases"]):
        g = (1 + profile.get("growth", 0)) ** ph.get("years", i)
        wl, store = [], 0
        for w in profile["workloads"]:
            for alg, share in ph["mix"].items():
                if share <= 0:
                    continue
                wl.append({"name": w["name"], "alg": alg, "peak_per_s": w["peak_per_s"] * g * share})
                pk = sum(SIZES.get(a, (0, 0))[0] for a in alg.split("+"))
                store += w.get("keys", 0) * share * (pk * 2 + 64)   # public + wrapped private, rough
        r = size_pool(wl, rates, **kw)
        sig_bytes = sum(x["peak_per_s"] * sum(SIZES.get(a, (0, 0))[1] for a in x["alg"].split("+")) for x in wl)
        r.update(phase=ph["name"], peak_signature_bytes_per_s=sig_bytes, key_storage_bytes=int(store))
        out.append(r)
    return out
