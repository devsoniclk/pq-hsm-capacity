"""pq-hsm-capacity: how many HSMs does your post-quantum migration need?"""
import argparse, json, sys
from .model import plan, wait_percentile


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pq-hsm-capacity", description=__doc__)
    ap.add_argument("profile", help="workload and migration phases JSON")
    ap.add_argument("--bench", required=True, help="JSON of measured signatures/s per HSM per algorithm")
    ap.add_argument("--slots", type=int, default=1, help="parallel signing engines per HSM")
    ap.add_argument("--max-util", type=float, default=0.7)
    ap.add_argument("--latency-ms", type=float, default=50)
    ap.add_argument("--pct", type=float, default=0.99)
    ap.add_argument("--redundancy", type=int, default=1, help="spare HSMs (N+k)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        prof = json.load(open(a.profile)); bench = json.load(open(a.bench))
        rates = {k: v for k, v in bench.items() if not k.startswith("_")}
        rows = plan(prof, rates, slots=a.slots, max_util=a.max_util, latency_ms=a.latency_ms, pct=a.pct, redundancy=a.redundancy)
    except (OSError, ValueError) as e:
        print(f"error: {e}", file=sys.stderr); return 2
    if a.json:
        print(json.dumps(rows, indent=2)); return 0
    print(f"{'phase':<22}{'HSMs':>6}{'active':>8}{'util':>7}{'p' + str(int(a.pct * 100)) + ' ms':>9}{'sig MB/s':>10}{'key MB':>8}")
    for r in rows:
        print(f"{r['phase']:<22}{r['hsms']:>6}{r['active']:>8}{r['utilisation']:>7.0%}{r['p_latency_ms']:>9.1f}"
              f"{r['peak_signature_bytes_per_s'] / 1e6:>10.2f}{r['key_storage_bytes'] / 1e6:>8.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
