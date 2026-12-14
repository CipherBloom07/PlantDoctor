# FarmHandy | PlantDoctor

Offline-first Android farmer handbook and plant health assistant for Zimbabwe. Repository: PlantDoctor; working product name: FarmHandy.

**Development status:** initial foundation, not approved for field use. No trained model, reviewed translations, audio, or approved chemical treatments are shipped yet. Never use prototype content as a diagnosis or prescription.

Architecture: native Kotlin Android (minSdk 21), Room storage, TensorFlow Lite model planned, optional FastAPI/PostgreSQL backend. Core workflows remain offline. See `docs/architecture.md` for implementation scope and safety gates.
