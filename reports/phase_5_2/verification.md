## Runtime, integrity and release audit

The RTX 4050 Laptop GPU has approximately 6 GB of dedicated memory. The experiment used existing development data with about 34 GB free at planning time. Avoided bulk acquisitions. Benchmarks are observed wall times from one Windows laptop and include local I/O. Torch peak allocation excludes other processes and CUDA driver reservation. Some stages ran concurrently. These are neither production throughput estimates nor peak system RAM measurements.

| Stage | Wall seconds | Compute |
|---|---:|---|
| Spread training and calibration | 53.44 | CUDA, 519,448,064 B peak allocated |
| Frozen spread comparison | 59.32 | CUDA, 366,505,984 B peak allocated |
| Initial intervention panel | 129.28 | Three CPU workers |
| Weather stress | 36.68 | Three CPU workers |
| Budget follow-up | 97.29 | Three CPU workers |
| Oregon refit and evaluation | 2.24 | CPU |

**Training diagnostics.** Elapsed is cumulative seconds from start. Fold −1 denotes the full fit. Losses across target definitions have different support.

| name    |   fold |   n |   first_loss |   final_loss |   elapsed |
|:--------|-------:|----:|-------------:|-------------:|----------:|
| augment |      0 | 382 |      0.36339 |      0.21176 |   7.96621 |
| augment |      1 | 382 |      0.35100 |      0.21017 |  10.69968 |
| augment |      2 | 382 |      0.34077 |      0.22658 |  13.51040 |
| augment |     -1 | 573 |      0.33350 |      0.21925 |  17.43696 |
| native  |      0 | 382 |      0.36215 |      0.22304 |  23.64430 |
| native  |      1 | 382 |      0.35209 |      0.22436 |  26.58718 |
| native  |      2 | 382 |      0.33678 |      0.23382 |  29.57659 |
| native  |     -1 | 573 |      0.34076 |      0.22700 |  33.82986 |
| context |      0 | 382 |      0.34936 |      0.21693 |  40.22574 |
| context |      1 | 382 |      0.35582 |      0.22806 |  43.18590 |
| context |      2 | 382 |      0.33425 |      0.23278 |  46.09516 |
| context |     -1 | 573 |      0.32803 |      0.21987 |  50.34687 |

### Compatibility and checksums

No prior tracked file was modified. Production frontend and backend remain untouched. No change was made to the original dataset construction, model paths, schemas or holdout protocol. The earlier primary is unchanged and release authorization remains false. The frozen split digest covers the inventory, not the content of locked observations. The absence of test reads is supported by the development-only reader and logged cohorts. A digest alone cannot establish access history.

| Artifact | SHA-256 |
|---|---|
| Phase 5.1 archive | a3cd51df0bb249f09b41cfbd704add20911078d90c9b4de44b02315441ceea88 |
| Split inventory | a393d4a301784145828c538fe14c5a0e3f18bc91f2f1c674466dfc4134bad085 |
| Frozen protocol | 77014b11b6311b702e4d2110416442410f7d98b44b0fb2a5bc5a3bfbcf37b5c6 |
| Phase 5.2 archive, 4,127,873 bytes | 5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346 |
| Bundled selection manifest | ce2c58f3d9fea27fa7386b79c35ce98cbceb561fdf119ea023eb0bbf1c3f9bd4 |

| file                           | SHA-256                                                          |
|:-------------------------------|:-----------------------------------------------------------------|
| phase3_v1/config.json          | 32a78df8e14b1ed12c75f8d6d2629204e227613082ebc3e2c1a6b1eb4d3670ef |
| phase3_v1/direct_net.pt        | fed0fda5a968358da18c763404dacd981ebf2cbf78b164a77b2e6c45348a8882 |
| phase3_v1/direct_tree.txt      | 2248f921baa75a604f06367b10057c8957a4c9ee0421e6011e6bd02088996b0d |
| phase3_v1/guided_net.pt        | 3828a8e65e9ca6203e9bce3af77519a1435a72137394505caa345e8d5b12e138 |
| phase3_v1/guided_tree.txt      | 481306a6d32fd530d8c0085765350a29477dd93414cb5cf61e0836c38bea70a5 |
| phase3_v1/lightgbm.txt         | b7e28c4f43854cbc76b84db51e1fee352dffe7f83daf1c3d0ef2f7f2a959c496 |
| phase3_v1/logistic.json        | 59ce5bb4259d5d7ed2eb4d734195a25619b1d59e50fde2d07d63e1cad74c8291 |
| phase3_v1/xgboost.ubj          | b88bfdfc84a83f129f5c5ce3051392bf6272024bf32c991e91bd3af45298abf6 |
| phase3_v1/prevent.json         | 5eeb5ec0475ad8b4e501dcef441f7349839c76f83028366e8811cea7f50f0fd8 |
| phase3_v1/prevent_lightgbm.txt | 019be25fc2bf5eb7d576f6d92d2b3c3acfe5f836e3aea965eb07a83750c9a81e |
| phase3_v1/prevent_xgboost.ubj  | 881eb6844ffa5db672171a5660ee38da1316df480739a5b846796c91812936b7 |
| phase5_v2/current_bce.pt       | 43f8cd4a46e938d4d018025417ba6152f1230cf864cdfc43aeffdad85dfd661c |
| phase5_v2/current_fusion.pt    | ed9e5b15eaab4892aae6c8f4cfa293b936774226a3a744726b96d4f4c2aae389 |
| phase5_v2/expanded_bce.pt      | ac7fb3ab893b374636589fd6b992fe73131b177b2e2cfebf4c3a82ee2070fb01 |
| phase5_v2/expanded_boundary.pt | a3e3d21ef0f955c2c89fa40567a154109d9bde86823929af55dd4fd7892aef41 |
| phase5_v2/expanded_dice.pt     | 7efe5e053c3e423d2adea3e866408983a9797121c9839b3cf9185766fcf25bf4 |
| phase5_v2/expanded_fixed.pt    | 33ffbeb5f3b956c0729c866dc0806847fe4adc8667fc6ae379cc49ce3878069f |
| phase5_v2/expanded_focal.pt    | 0654a24922aef8196f89b5edd9d8054caa0c8728ff9a9ed0039df11213d33b53 |
| phase5_v2/expanded_fusion.pt   | b4e448befdcd432ea2110ad3bee625ea9aa22f3bc66492280d761c0d00a2323b |
| phase5_v2/expanded_hard.pt     | 2722d8f679df681cd53804f3e40f8150f1bdd64e0d5d34bcee969b14aef1ca50 |
| phase5_v2/hazard.json          | 6bfbcccc659087ba6a8eae6db47359152740a023af4500addd7de98c6c95395d |
| phase5_v2/hazard.pt            | 2b1b355ced95efefb61de14e92b5de554a861e048b8c0582d569060564f65bbb |
| phase5_v2/odf.json             | c68484c2cf40e3fe40bd240a8c2f2209cb2a68cf760ad62165d1cd5af2a7a44a |
| phase5_v2/odf.txt              | 46e3635cc4a19731ed823d029d0f4adefc7bbf85bcfbb8b32e0a903c8aaa63cf |
| phase5_v2/odf.ubj              | 12fbe3f510d48a95f6f25d323d3c4a332260e5b5e613faa164e262df6ce0c159 |
| phase5_v2/spatial.json         | 160d3fcda3633a4ffdfe314115e026118a228d46e1b95feeeb9b0cd4550588f2 |
| phase51_v3/heads.json          | 0afd8a8964f000839c6ac4b09dad524fd1b1f502bb4c6a701fb7a854090cb476 |
| phase51_v3/sites.json          | 6b669ae0b167a52cd29d145beb91e9a99aaa70c14cb70a3742c83f70b3c6b1db |
| phase52_v4/spread.json         | 48abca189d55872d3022116a8ef39bea2931c1f80533f548d46d2594e052a21b |
| phase52_v4/augment.pt          | fd0ffe4538e88cc0706f4a12c4370822ecd6c3fb898f47a02d4a77ebca420993 |
| phase52_v4/native.pt           | b572d281a5c46bdf858db7ee0f4a1a46125032cb381e72343fe4f362f8a2bfbc |
| phase52_v4/context.pt          | b6b29d1b110d66a3e2a2e2da1015fed398c273c1fa6c17ff13cb6a6a7b87f003 |
| phase52_v4/calendar.json       | 29dfda54017c25bdc4afae9abb7ab16f02286a128d58f89841f460b22fa51862 |

The initial package check failed closed because the calendar metadata named the source digest as the model digest. Separating the two fields and refitting reproduced the same model bytes. The final ZIP uses sorted paths and fixed timestamps. Its 28 inherited inference files match the prior manifest. Training caches and raw data remain outside the ZIP. The manifest embedded in the archive is the hash authority for each file. Prefer the archive copy if a text checkout rewrites line endings.

**Extracted-release examples.** Arkansas 2019 input, synthetic assets and Roseburg 15 July 2023. Lines show forecast tag, measured milliseconds excluding load and cumulative added 100 m cells at each horizon. One case is insufficient for latency comparison. The context network requires extra observed fields. Its absence triggers the documented native fallback in the research adapter.

```text
{'sha256': '5ac62ca1887bb03b753107e2e9577b1e42888d00a325c5f639a6d3b170a09346', 'manifest_sha256': 'ce2c58f3d9fea27fa7386b79c35ce98cbceb561fdf119ea023eb0bbf1c3f9bd4', 'bytes': 4127873, 'files': 33}
react 395.0880999909714 [0, 315, 407, 516]
native_rank 58.88160000904463 [0, 640, 656, 677]
Verified extracted files and generated v1 payloads ((0, 'timed'),)
```

**Independent replay.** Checked both ranked alternatives from raw development issues on CPU against saved GPU results, including native proposed counts and IoU. Also verified the calendar source and reconstructed the daily example from raw weather. The largest Brier drift was approximately 0.0000011. Repeated 24 further starts, comparing 14 outcomes across both endpoints and all three arms. Recomputed 180 progression contrasts and 160 budget comparisons from saved paired rows. Execution times were excluded from deterministic simulation equality checks.

```text
Verified archive and calendar source
Verified daily weather feature reconstruction
CPU archive vs GPU, rows / native count or IoU discrepancies / max Brier drift 1268 0 1.0546066593619674e-06
Verified paired estimates and intervals 180
Repeated runs, 24 confirmation tiles x 3 policies x 2 endpoints 144 matched metrics 14
Verified paired estimates and intervals 16
Verified paired estimates and intervals 16
Verified paired estimates and intervals 16
Verified paired estimates and intervals 16
Verified paired estimates and intervals 16
Verified paired estimates and intervals 16
Verified paired estimates and intervals 16
Verified paired estimates and intervals 16
Verified paired estimates and intervals 16
Verified paired estimates and intervals 16
Spatial groups, additional avoided area 12 {'n': 79, 'groups': 78, 'delta': np.float64(0.0040506329113923455), 'lo': np.float64(0.0019230769230768369), 'hi': np.float64(0.006538461538461477)}
Spatial groups, additional avoided area 24 {'n': 79, 'groups': 78, 'delta': np.float64(0.009113924050632953), 'lo': np.float64(0.004177215189873448), 'hi': np.float64(0.01474358974358976)}
```
