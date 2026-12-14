# Stage 10 — research evaluation and Android policy parity

Stage 9 training run: https://github.com/CipherBloom07/PlantDoctor/actions/runs/49238106196 (completed successfully). Training: 1384 images; validation: 253; test: 328 (128 Makerere leaf images and 200 Fashion-MNIST proxies). INT8 model: 2,715,272 bytes. Raw test accuracy 311/328 (94.82%), leaf-only 111/128 (86.72%), supported leaf-only 80/85 (94.12%). Raw confusion matrix, label order healthy/rust/angular leaf spot/nonplant proxy:
```
39  3  0   0
 0 41  2   0
 1 11 31   0
 0  0  0 200
```
The validation search found no policy satisfying all exploratory criteria. Frozen policy enabled=false, confidence=1, margin=1. All 328 test predictions withheld; supported coverage 0%; accepted accuracy undefined. Zero false acceptance from rejecting everything is not evidence of useful rejection. Angular leaf spot recall 31/43; 11 misclassified as rust and 1 as healthy. The 200 proxy test images were classified correctly, but these low-resolution product images do not represent real farm negatives. No independent Zimbabwe field evaluation or near-duplicate/capture group audit. Do not tune a replacement policy on these held-out results.

## Android debug bench
MundaWise v0.5.0-dev supports exact label order for the two-output Stage 7 and four-output Stage 9 contracts. Model SHA-256 and tensor shape verified; explicit Boolean policy and finite thresholds required. Disabled or absent policy always abstains. Enabled policy mirrors Python confidence/margin and supported-class checks. Research scores are shown separately from decision; no chemical advice, observation write or normal Plant Doctor integration. All files remain local. Added elapsed time for file reading, preparation and inference; not a full cold start or memory benchmark. Use trusted local model files only. Stage 9's current manifest should always show unable to diagnose. Debug build does not bundle weights.

## Next research priority
Collect distinct, reviewed field leaves, realistic non-plant photographs and unseen disease challenge images. Expand the maize and tomato research coverage without claiming full recognition. Compare architectures and improve the data; evaluate a fresh independent test set. Maintain all production gates. 
