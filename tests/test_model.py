import math, os, unittest
from pq_hsm_capacity.model import erlang_c, wait_percentile, size_pool, plan, op_time
import json
EX = os.path.join(os.path.dirname(__file__), "..", "examples")


class T(unittest.TestCase):
    def test_erlang_c_known(self):
        # textbook: c=2, a=1 Erlang -> P(wait) = 1/3
        self.assertAlmostEqual(erlang_c(2, 1.0), 1 / 3, places=6)
        self.assertEqual(erlang_c(2, 2.0), 1.0)

    def test_mm1_wait(self):
        # M/M/1: P(W > t) = rho * exp(-(mu - lam) t)
        lam, mu, p = 0.5, 1.0, 0.99
        t = wait_percentile(1, lam, mu, p)
        self.assertAlmostEqual(0.5 * math.exp(-0.5 * t), 0.01, places=6)

    def test_hybrid_costs_sum(self):
        r = {"a": 100, "b": 50}
        self.assertAlmostEqual(op_time("a+b", r), 0.01 + 0.02)

    def test_pq_needs_more(self):
        rates = {"ecdsa-p256": 1572, "ml-dsa-65": 56}
        e = size_pool([{"name": "x", "alg": "ecdsa-p256", "peak_per_s": 100}], rates)
        q = size_pool([{"name": "x", "alg": "ml-dsa-65", "peak_per_s": 100}], rates)
        self.assertGreater(q["hsms"], e["hsms"] * 2)
        self.assertLessEqual(q["utilisation"], 0.7)

    def test_latency_impossible(self):
        with self.assertRaises(ValueError):
            size_pool([{"name": "x", "alg": "slow", "peak_per_s": 1}], {"slow": 10}, latency_ms=50)

    def test_missing_rate(self):
        with self.assertRaises(ValueError):
            size_pool([{"name": "x", "alg": "nope", "peak_per_s": 1}], {})

    def test_example_plan_grows(self):
        prof = json.load(open(os.path.join(EX, "profile.json")))
        bench = {k: v for k, v in json.load(open(os.path.join(EX, "bench.json"))).items() if not k.startswith("_")}
        rows = plan(prof, bench)
        self.assertLess(rows[0]["hsms"], rows[2]["hsms"])
        self.assertGreater(rows[-1]["peak_signature_bytes_per_s"], rows[0]["peak_signature_bytes_per_s"] * 20)


if __name__ == "__main__":
    unittest.main()
