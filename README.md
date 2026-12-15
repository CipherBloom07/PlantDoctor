# MundaWise

Repository: PlantDoctor (unchanged). Previously named FarmHandy. Android application ID and existing local database are retained for compatibility.

Offline-first Android farmer handbook and plant health assistant for Zimbabwe.

**Prototype only.** No trained model, expert-approved prescriptions, reviewed translations or recorded audio are shipped. Do not use this prototype for field diagnoses or treatment decisions.

## Run (Windows / Android Studio)
Open the repository in Android Studio, install Android SDK 35 and use JDK 17. If Gradle is not installed, use Android Studio's Gradle integration or install Gradle 8.9 and run:
```powershell
gradle wrapper --gradle-version 8.9
.\gradlew.bat :app:assembleDebug :app:testDebugUnitTest
python tools/validate_content.py
```
Install the resulting debug APK on a test device. Release builds are deliberately disabled until reviewed content, translations, model and safety checks are complete.

## Current implementation
- Native Android app, API 21 minimum; English prototype UI.
- Offline crop catalogue, guided symptom recording, camera/gallery photo preview, local history using Room.
- Uncertainty-safe diagnosis contract: unavailable model yields no prediction; no chemical advice displayed.
- Five-crop / 20-problem draft knowledge base, content validation, domain tests and CI definition.
- Architecture and acceptance gates in docs/architecture.md.

No internet permission is requested in this prototype. See the architecture document for deferred model, languages, audio, signed packs, expert queue, and backend.

## Stage 2: interface and handbook navigation
- Green, lightweight native UI with vector icons, 48dp+ actions, system-bar insets, and contextual Back navigation.
- Searchable offline crop problem index and individual draft problem pages. Field observation guide included; approved agronomy content is not yet available.
- GitHub Actions publishes the debug APK artifact after successful build/test/lint. Obtain it from the Actions run summary; debug only, not for field distribution.

## Stage 3: Plant Doctor observation workflow
Crop-specific guided checks (maize, tomato, beans), yes/no/not sure answers, offline observation review and basic photo brightness/detail checks. No disease classification occurs until a validated model and plant rejection mechanism exist. The ML manifest validator and preparation guide are in `ml/` and `docs/stage3-ml.md`. No data or model binaries are included.

## Stage 4: research model training
See [ML training guide](docs/stage4-training.md). Two lightweight architectures, local reviewed dataset intake, training, validation-based selection, float/INT8 export and held-out evaluation are implemented as research code. No dataset or trained model is included. App diagnosis stays disabled.

## Stage 5: dataset acquisition
See [dataset acquisition and quarantine](docs/stage5-datasets.md). The Makerere downloader and public source audit are configured; candidate inventory, review export and exact label mapping are implemented. No images are automatically approved or committed to Git. A real reviewed dataset is still required before training.

## Stage 6: image review and dataset expansion
See [local review workspace](docs/stage6-review.md). New candidate sources, local expert review UI, non-destructive inventory expansion and approved coverage audit. No automatic approval or real training.

## Stage 7: public-source bean research pilot
See [restricted pilot benchmark](docs/stage7-pilot.md). This separate experiment uses the original Makerere public source partitions for healthy bean vs bean rust. It does not certify labels or enable the app. The full approved dataset gate is unchanged. Public CI publishes research metrics only; local training also writes TFLite models.

## Stage 8: Android research inference bench
See [offline research testing](docs/stage8-android-research.md). Debug-only launcher and TensorFlow Lite runtime for the restricted bean pilot. No model bundled or farmer diagnosis enabled; requires trusted local model files and device validation.

## Stage 9: research rejection experiment
See [four-output reliability research](docs/stage9-reliability.md). Trains a source-only bean model with angular leaf spot and Fashion-MNIST non-plant proxy exclusions, validation-only abstention and held-out research metrics. No farmer-facing model or release approval.

## Stage 10: reliability results and Android research parity
See [Stage 10 evaluation](docs/stage10-evaluation.md). Debug research supports both pilot manifests and the validation-frozen abstention rule. The four-output experiment failed to meet exploratory validation criteria; its policy is disabled. The normal app still does not perform AI diagnoses.

## Stage 11: Maize Doctor data foundation
See [Maize Doctor dataset and training workflow](docs/stage11-maize.md). Public-source discovery, selective CC0 Dataverse acquisition, quarantine, image inventory, human review, Zimbabwe test gate and a three-class research training entry point are implemented. No maize images have been downloaded, approved or trained yet.

## Stage 11B: maize acquisition audit
See [bounded acquisition](docs/stage11b-acquisition.md). Automated catalogue discovery and conditional single-archive MSV acquisition; reports only in public CI. No bulk dataset download or auto-approval.

## Stage 11C: three-class maize candidate quality audit
See [Stage 11C](docs/stage11c-maize-quality.md). YEESI healthy, MSV and FAW source archives are audited for image readability and exact duplicates. No images automatically approved or trained.

## Stage 11D: conditional maize research benchmark
See [Stage 11D](docs/stage11d-maize-research.md). Metadata retry recovery, heuristic duplicate grouping, and a separate source-only maize training benchmark conditional on successful acquisition and split coverage. No reviewed dataset gate changed; no farmer-facing model enabled.

## Stage 11E: maize research evaluation and Android bench
See [maize evaluation and offline bench](docs/stage11e-maize-evaluation.md). A real three-class maize source benchmark completed. Debug Android accepts its exact ordered score-only contract; no diagnostic output or bundled weights. No field validation.

## Stage 12: Tomato Doctor source benchmark
See [Tomato Doctor research](docs/stage12-tomato.md). Author-source PlantVillage controlled leaf benchmark for healthy tomato, early and late blight; original test held out, upstream leaf-group checks and unsupported disease challenge. No farmer diagnosis approval or model redistribution.

## Stage 12B: tomato research evaluation and Android compatibility
See [tomato evaluation](docs/stage12b-tomato-evaluation.md). The source benchmark completed; the debug bench accepts its exact ordered contract and displays scores while withholding every diagnostic prediction. No bundled weights or field approval.

## Stage 13: offline Farmer's Handbook education
See [Stage 13 handbook](docs/stage13-handbook.md). Twenty source-linked educational drafts for five crops, observation prompts, prevention discussion topics and offline references. Separate from unverified treatment records; no agronomist approval or chemical prescription.

## Stage 14: language and speech preview
See [Stage 14](docs/stage14-language.md). Persistent English/Shona draft interface selection, translated observation prompts and optional installed offline voice playback. Some handbook fields and disease names remain English. No reviewed translation or recorded audio shipped.

## Stage 15: local farm records
See [Stage 15](docs/stage15-farm-records.md). Offline farms, fields, activity logs and optional field-linked observations. Non-destructive Room migration v1 to v2. No cloud synchronization or account system enabled.

## Stage 16: FastAPI/PostgreSQL sync foundation
See [development backend and sync protocol](docs/stage16-backend.md). Account-scoped farm/field/activity mutations, idempotent retries, revision conflicts, atomic batches and cursor-based change feed. Disposable PostgreSQL CI; no deployment or Android cloud sync enabled.

## Stage 16B: manual Android development sync
See [Stage 16B](docs/stage16b-android-sync.md). Explicit consent, HTTPS-only transport, persistent mutation retry and account/server binding. Conflict stops without overwriting local data. No live server configured; fictional data only.

## Stage 17: Agricultural expert portal
See [Stage 17](docs/stage17-expert-portal.md). Staff-only browser workspace at /portal, draft submission and independent review decisions, revision checks and audit history. No content publication or treatment approval enabled.

## Stage 18: signed educational development packs
See [Stage 18](docs/stage18-education-packs.md). Operator-selected exact reviewed revisions, offline signature verification and monotonic version import. Default build has no trusted key, import disabled. No production publication or treatment authorization.

## Stage 19A: expanded tomato reliability experiment
See [Stage 19](docs/stage19-reliability.md). Seven-output source benchmark, known exclusions, unseen challenge and strict validation-frozen abstention. No field approval or Android activation.

Stage 19B repairs insufficient maize leaf-group coverage in the tomato benchmark. The other-crop exclusion proxy is healthy potato only; no change to production diagnosis authorization.

Stage 19C separates known-exclusion training from missing unseen-disease evaluation and adds a local-only independent Zimbabwe field audit for maize, beans and tomato. See Stage 19 documentation. No real field dataset or diagnostic approval is implied.

## Stage 20A: performance and privacy hardening
See [Stage 20](docs/stage20-performance.md). Bounded thumbnail decode and sync scans, shared Room instance, APK size report, ADB cold-launch measurement and redacted validation errors. No physical-device performance claims.

Stage 20B adds restricted farm/staff PostgreSQL runtime roles and transaction-scoped farm RLS, with limited-login tests. Enable the restricted DB guard for deployment; see Stage 20 docs.

## Stage 21A: hosted backend preparation
See [Stage 21](docs/stage21-hosting.md). Vercel FastAPI entry point, dedicated managed PostgreSQL guards, TLS verification, read-only preflight and smoke tests. No live project or public URL provisioned.
