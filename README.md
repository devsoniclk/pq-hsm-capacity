# pq-hsm-capacity

How many HSMs does your post-quantum migration need?

Post-quantum signing on current HSMs is much slower than ECDSA. One published test of a Thales HSM through Ascertia ADSS measured about 1,572 ECDSA P-256 signatures per second against about 93 for ML-DSA-44 and 56 for ML-DSA-65. A fleet sized for today's ECDSA traffic can miss its latency targets on migration day, and hybrid (composite) signing, which does both, is slower still.

pq-hsm-capacity sizes the fleet for each phase of your migration. It models each HSM as parallel signing engines, queues requests across the pool (M/M/c, Erlang C), and finds the smallest number of HSMs that keeps utilisation under a ceiling and p99 latency under target, plus N+k spares. It also reports signature bandwidth and key storage growth.

```
pq-hsm-capacity examples/profile.json --bench examples/bench.json
pq-hsm-capacity profile.json --bench my-bench.json --latency-ms 20 --pct 0.999 --redundancy 2 --slots 4
```

`profile.json` lists workloads (peak signatures per second, number of keys), yearly growth, and migration phases, each with an algorithm mix such as `{"ecdsa-p256": 0.8, "ecdsa-p256+ml-dsa-65": 0.2}`. `bench.json` holds signatures per second per HSM per algorithm.

**Measure your own HSM.** The example benchmark is from one published vendor test (blog.ascertia.com) and will not match your hardware, firmware or partitioning.

## Install

```bash
pip install "git+https://github.com/devsoniclk/pq-hsm-capacity.git"
```

## Limits

Poisson arrivals and exponential service times; bursty traffic needs more headroom. Key storage is a rough estimate.

## Related work

Vendors publish benchmarks and guidance (for example draft-reddy-pquip-pqc-hsm and Azure Managed HSM scaling guidance). We found no open source tool that turns benchmarks and a migration plan into a fleet size.

MIT licensed. No dependencies.
