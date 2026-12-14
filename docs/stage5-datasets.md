# Stage 5 — data acquisition and quarantine

Makerere original source: https://github.com/AI-Lab-Makerere/ibean (upstream README declares MIT and expert-labelled Uganda field images). Download original train, validation and test archives; only healthy and bean rust map to existing MundaWise labels. Angular leaf spot is not anthracnose and is excluded. Original test remains reserved, not MundaWise's Zimbabwe test set. Public source acquisition workflow stores only counts and archive hashes, not images or review records. Candidate images are not automatically approved.

PlantVillage exact folder mapping: https://github.com/spMohanty/PlantVillage-Dataset/tree/master/raw/color . Five matching classes. Rights review is still required; no automatic download of this source. After rights review, place chosen original class folders under ml/data/plantvillage/ (nested raw/color allowed). Soybean is not common bean, bacterial spot is not bacterial wilt, mites are not whitefly, and gray leaf spot is not northern leaf blight. Do not relabel. Tanzania common bean dataset (healthy, rust, anthracnose): https://zenodo.org/records/15685315 ; candidate for later rights and provenance review; no acquisition performed.

## Local Windows commands
From PlantDoctor root (Python 3.11+):
```powershell
python ml/acquire_makerere.py --root ml/data
python ml/inventory.py --root ml/data --output ml/data/review.csv --report ml/data/coverage.json
```
Open review.csv locally. Every candidate remains PENDING. Check the actual image and rights, record reviewer, source URL, licence, evidence, consent status, real capture group, assigned split, field flag and country. Do not invent groups; if missing, conservatively group images by collection/session or withhold. Review near duplicates and exact duplicates across splits before approval. A hash identifies bytes, not plant identity. Add expert-labelled Zimbabwe images as review rows using the same columns and true capture groups. Source test images cannot be reassigned to train; non-Zimbabwe images cannot be exported to independent local test. No private data in public GitHub.

Only after every target label has reviewed coverage in all splits:
```powershell
python ml/review_to_manifest.py --review ml/data/review.csv --root ml/data --output ml/data/manifest.csv
```
Then follow stage4-training.md. The export validates coverage and integrity; human sign-off remains essential. It cannot prove identity, rights, or genuine independent field provenance. Do not publish a model from incomplete data. Full 17-class training remains blocked until coverage and minimum counts are met. No automatic split generation or fabricated images.

## HTTP 403 recovery
The original Google Cloud endpoints are unavailable (403). The downloader now uses the Makerere AI Lab Hugging Face mirror at https://huggingface.co/datasets/AI-Lab-Makerere/beans/tree/main/data. Each archive must match both the published original byte length and SHA-256 before extraction. If a network blocks programmatic downloads, download train.zip, validation.zip and test.zip in a browser from that page and run `python ml/acquire_makerere.py --root ml/data --archive-dir <folder>` instead. Existing quarantine is never overwritten; failed downloads leave no completed dataset. Run inventory only after acquisition exits successfully. Candidate review rules are unchanged.

## Timeout recovery
Acquisition caches pinned archives in ml/data/.makerere-downloads. Partial bytes survive interrupted connections and process exits; rerun the same command to resume if the server honors HTTP Range. If it ignores Range, only that archive restarts. Complete archives are reused after checksum verification. Eight retries by default, adjustable with --attempts and --timeout. Validation and test archives download before the larger train archive. An integrity mismatch fails closed; rename only the affected cached archive/partial after inspecting it, then retry. The previous temporary-file downloader did not retain its failed transfer. Existing extracted quarantine and review files remain protected.
