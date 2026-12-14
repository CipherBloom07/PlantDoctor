# Stage 4: research ML training
Python 3.11 isolated environment; TensorFlow 2.15.1 pinned for reproducible legacy Keras conversion, not a claim of latest version or production security. MobileNetV3-Small vs MobileNetV2; RGB 160x160, transfer learning, class weighting and image augmentation. The pipeline exports float and full INT8 TFLite, calibrates logits on validation, compares validation macro F1 subject to 10 MB limit, then evaluates selected candidate on the held-out field set. 0.80 is an exploratory threshold, not a validated safety threshold. Negative false acceptance is reported. Device performance is not measured. Two-stage crop recognition and independent non-plant rejection remain pending; the current joint classifier is a research baseline.

## Dataset acquisition
Candidate upstream sources: https://github.com/spMohanty/PlantVillage-Dataset and https://github.com/pratikkayal/PlantDoc-Dataset. See ml/sources.csv. The repositories do not establish all target classes or rights for every image. Do not use unreviewed scraped images or publish farmer photos. Collect local field images with appropriate consent, expert labels and capture-group identifiers; review near duplicates manually. Prepare ml/data/manifest.csv from ml/manifest.template.csv; exact label IDs in ml/labels.json. Minimum 20 training, 5 validation and 5 held-out field test per label is an engineering floor only (510 total for 17 labels); larger independent class-balanced sets are needed for reliable estimates. A field-test flag is not proof of field provenance. No actual data has been acquired or approved. Missing labels must stay unsupported; do not invent examples.

## Windows (from repo root)
```powershell
py -3.11 -m venv ml/.venv
& .\ml\.venv\Scripts\python.exe -m pip install -r ml/requirements.txt
& .\ml\.venv\Scripts\python.exe ml/smoke_test.py
& .\ml\.venv\Scripts\python.exe ml/validate_dataset.py --manifest ml/data/manifest.csv --root ml/data
& .\ml\.venv\Scripts\python.exe ml/train.py --manifest ml/data/manifest.csv --root ml/data --out ml/runs/run01
```
Training uses ImageNet weights by default (initial download); `--weights random` is an explicit research alternative. Data, runs and environment excluded from Git. Existing output folders are refused. Do not upload research artifacts or embed them in the app without review.

## Outputs
Each architecture: research.keras, float.tflite, int8.tflite. Run: evaluation.json and candidate_manifest.json with model hash, labels, input/output contract and app_install_allowed=false. Test report includes top-1/top-3, class precision/recall/F1, confusion matrix, ECE, negative false acceptance, weak classes, float/int8 agreement, local inference timing. Synthetic CI only exercises architecture construction, converter and metric plumbing; not accuracy or full training. Actual mobile integration, low-end hardware testing, robust rejection, independent approval and signed model releases remain blocked. Reference: https://developers.google.com/edge/litert/conversion/tensorflow/quantization/post_training_quantization
