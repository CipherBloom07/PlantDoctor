# Stage 3: model development and validation

Prototype questionnaires record observable signs, not rule-based diseases. Photo checks are heuristic preview checks, not a reliable blur or plant-presence detector. Camera capture still uses a thumbnail; full-resolution bounded capture is pending. No model has been trained and no accuracy is claimed.

## Dataset
Use approved public sources (e.g. PlantVillage and PlantDoc after checking dataset-level and image-level licence permissions) and consented Zimbabwe field images. Target maize, tomato, beans. Expert-confirm labels; include healthy, unknown and non-plant negatives. Never infer licences or consent from a URL. Record source, licence, reviewer, capture group (plant/session/location grouping), split, and SHA256. Keep near duplicates and same capture group in one split; hold out a separately acquired field test set. The manifest validator checks exact duplicates, declared groups, label IDs and file integrity. It does not establish legal permission, image validity, or near-duplicate detection.

## Local commands
```powershell
python ml/validate_dataset.py --manifest ml/data/manifest.csv --root ml/data
```
Use ml/manifest.template.csv and ml/labels.json. All labels are candidate targets, not approved diagnoses. Dataset must contain each label in train, validation and test before the validator passes. Store images outside Git. Never upload farmer photos to the public repository.

## Training and release gates
Compare MobileNetV3-Small and EfficientNet-Lite0 or another documented small alternative; use class-balanced train sampling, realistic augmentation, int8 quantization with representative training samples only; evaluate calibration, per-class precision/recall, confusion matrix, top-1 and top-3, unknown/non-plant rejection and float/int8 agreement on a separate field set. Record device latency, size, RAM and cold start. A passing manifest is not a model approval. Do not enable inference or production release until independent review confirms a supported model, class mappings, confidence and plant-presence gates. No image or TFLite binary is supplied in this stage.
