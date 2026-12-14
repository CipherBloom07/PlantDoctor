# Stage 11 — Maize Doctor data foundation

## Verified public candidate sources

1. Makerere University Maize Image Dataset, Harvard Dataverse DOI 10.7910/DVN/LPGHKK, CC0 1.0. Catalogue describes Healthy, Maize Streak Virus (MSV), and Maize Leaf Blight. The latter must remain an unspecified leaf-blight label; it must not be silently relabelled Northern Leaf Blight (NLB).
2. KaraAgro AI Maize, Harvard Dataverse DOI 10.7910/DVN/CXUMDS, CC0 1.0. Catalogue describes Healthy, Fall Armyworm, and MSV. Large multi-file collection; inspect exact file list and download only chosen archives.
3. FieldMaizeLeaf-8, Zenodo DOI 10.5281/zenodo.22162541, CC BY 4.0, 3,975 field images. Eight classes include Fall Armyworm damage, Northern Corn Leaf Blight, leaf spot, and four visual nutrient deficiency labels. Single Bangladesh site, single early-vegetative season and one smartphone model; nutrient labels were visually assessed, not laboratory confirmed. The 26.4 GB archive is not automatically downloaded.
4. TARI EWA-BELT maize dataset, Zenodo DOI 10.5281/zenodo.17085836, includes healthy, MSV, maize lethal necrosis and Exserohilum turcicum. Record states Copyright (C) 2025 TARI; do not download or reuse until written permission/licence is confirmed.

## Taxonomy rules

The draft taxonomy separates healthy, MSV, FAW damage, unspecified leaf blight, NLB, unspecified leaf spot, visually labelled N/P/K/Mg deficiencies, MLN, unknown and non-plant. Do not merge different diseases based on visual similarity. Nitrogen deficiency is a visual hypothesis until agronomically confirmed. FAW leaf damage is not a confirmed insect detection; this is a leaf-image classification task, not pest counting/localisation.

The first pilot label file contains only healthy, MSV and FAW damage. It does not claim NLB, nutrient deficiency or full maize disease coverage. No pilot can be trained until its source images have been inspected, mapped, permission-reviewed, grouped and split. A Zimbabwe field test is mandatory for the canonical training manifest.

## Discover and selectively download CC0 Dataverse files

From repository root, Python 3.11+:
```powershell
python ml/maize_dataverse.py list makerere
python ml/maize_dataverse.py list karaagro
```
The list command queries the current Harvard Dataverse version and returns file IDs, names, sizes and MD5 values. Review the source record and available storage/network before choosing files. Download only a selected file ID:
```powershell
python ml/maize_dataverse.py download makerere --file-id 123456 --accept-cc0 --max-gb 1
```
Replace the example ID with a real ID returned by the list command. No ID is hardcoded. Default maximum is 1 GB per file; raise it deliberately only after checking storage. Downloads resume where the server supports byte ranges and must pass Dataverse MD5 verification. Files are stored locally under ml/data/maize/raw and are never committed to GitHub. The script allowlists only the two catalogue-confirmed CC0 records.

## Quarantine and review

ZIP files only:
```powershell
python ml/maize_data.py extract --archive ml/data/maize/raw/makerere/selected.zip --destination ml/data/maize/extracted/makerere
python ml/maize_data.py inventory --root ml/data/maize/extracted --output ml/data/maize/review.csv --report ml/data/maize/coverage.json
```
Extraction rejects traversal, symlinks, duplicate paths, encrypted members and excessive archive sizes. Inventory records source folder names and SHA256 but deliberately leaves proposed labels, reviewers, rights evidence, capture group and split blank. Every row remains PENDING; duplicates and conflicting folders are flagged, never silently relabelled.

Review each image and fill proposed_label, review_status=APPROVED, reviewer, review_evidence, license, license_evidence, group_id, split, field_image, consent_status, country. Preserve source folder and original source split. Never split images from the same leaf, plant, plot, capture burst or collection group across partitions. Keep source test images withheld from train/validation and do not use non-Zimbabwe public images as the Zimbabwe field test.

Export the initial three-class reviewed manifest:
```powershell
python ml/maize_data.py export --review ml/data/maize/review.csv --root ml/data/maize/extracted --output ml/data/maize/manifest.csv --labels ml/maize_pilot_labels.json
```
Only after every pilot class has reviewed train/validation/Zimbabwe field-test coverage:
```powershell
python ml/train_maize.py --manifest ml/data/maize/manifest.csv --root ml/data/maize/extracted --out ml/runs/maize-pilot --labels ml/maize_pilot_labels.json
```
Model output remains RESEARCH_ONLY_NOT_APPROVED and app_install_allowed=false. No automatic Android model import, disease prescription or public deployment.

## Current stage status

Implemented: source registry, Dataverse metadata discovery, selective checksum-verified CC0 download, resumable transfer, safe ZIP extraction, candidate inventory, explicit review workflow, strict Zimbabwe test gate, three-class research training entry point, and CI unit tests.

Not completed: no maize images downloaded or reviewed, no maize model trained, no independent Zimbabwe maize dataset, no Android maize inference, no FAW object detection, and no expert-approved treatment guidance.
