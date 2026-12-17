# Sofa Fluff Denial

[![make.fun competition](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)
[![rank](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/Shanumameyra/sofa-fluff-denial/rank.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)
[![reward](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/Shanumameyra/sofa-fluff-denial/reward.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)

A family-friendly editorial cartoon for the make.fun **Sofa Fluff Denial**
pairwise image judge: a golden retriever sitting proudly amid exploded
sofa-cushion fluff, halo slipping, fluff on his nose, asking "WHO, ME?"

`main.py` is a deterministic, offline, pure-stdlib Python program. It draws
the scene with its own rasterizer at 2x supersampling, box-downsamples to
1024x1024, and writes a PNG (its own zlib-based encoder) to
`/output/entry.png`. No network, no external assets, no image APIs.

Run locally:

```sh
python3 -P -s main.py
```

License: MIT (see `LICENSE`).
