# Architecture and Phase 0 decisions

Working product: FarmHandy; repository PlantDoctor. Intended users: Zimbabwe smallholders, irrigation farmers, extension officers and administrators. Native Kotlin selected for API 21 and constrained devices; lightweight Views, Room and future TFLite/WorkManager. FastAPI + PostgreSQL chosen for optional backend; not provisioned. No secrets or external services needed for the first prototype.

## MVP target
Maize, tomato, beans; English and Shona, reviewed by native speakers; recorded audio; offline diagnosis with unknown rejection; reviewed handbook/prescription; signed pack exchange and APK sharing. Draft sample catalogue includes five crops, twenty candidate problems. Do not deploy as a farmer-facing product until gates are met.

## Data and module boundaries
- UI: navigation, camera/gallery preview, symptom recording.
- Domain: fail-closed diagnosis gate; treatment review gate.
- Data: versioned JSON catalogue, Room observations; no external network or photo persistence yet.
- Future: Room entities for Crop, Problem, Treatment, Lesson, CalendarEntry, Translation, AudioAsset, Source, Reviewer and versioned pack manifests; repositories, MVVM, DI, WorkManager, CameraX fallback, int8 TFLite adapter.
- Backend: versioned API, signed releases, resumable uploads, role-scoped expert queue, content review and append-only audit events. No endpoint currently exists.

## Safety and privacy
Draft catalogue is NOT a diagnosis or advice. No chemical recommendations, dosages, or product names. Release disabled. Production requires reviewed sources and translations, human-recorded audio, validated model, unknown and poor-image rejection, signature verification, tested consent and deletion. Never send photos without explicit consent. Local observation records currently contain crop/signs/date only; photos are transient and no backup/network permissions are enabled. Future sensitive data requires encryption and threat review.

## Verification gates
Measure APK <25 MB, cold start <4 s, peak diagnosis RAM <150 MB, inference <3 s and model <10 MB on actual 1 GB Android 5/Go hardware. No measurements claimed. Test airplane mode, low storage, rotation/process death, interrupted sync, pack tampering, language changes, model calibration and real Zimbabwe field-image evaluation. Dataset licences and agronomist sign-off required.

## Delivery sequence
1. Foundation and CI: this commit; build/CI execution pending.
2. Structured knowledge base, complete review workflow and offline handbook.
3. Train and evaluate crop/problem recognition; image rejection; crop-specific symptom decision trees and reference photos.
4. Reviewed prescriptions, Shona and Ndebele, recorded audio, signed offline packs and sharing.
5. Expert queue, FastAPI/PostgreSQL and admin roles; then record book and seasonal calendar.
6. Later market, livestock, community and irrigation system integration.

Open dependencies: authorised AGRITEX/agronomist reviewers, native-language reviewers, recorded audio, licensed local field images and real low-end test phones. No synthetic accuracy claims or invented chemical registrations.
