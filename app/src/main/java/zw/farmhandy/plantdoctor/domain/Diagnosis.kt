package zw.farmhandy.plantdoctor.domain

enum class ReviewStatus { UNVERIFIED, VERIFIED_BY_AGRITEX, VERIFIED_BY_AGRONOMIST }
data class Candidate(val id: String, val confidence: Float)
sealed interface Diagnosis {
    data object Unknown : Diagnosis
    data class Possible(val candidates: List<Candidate>) : Diagnosis
}
object DiagnosisGate {
    fun assess(modelValidated: Boolean, qualityAccepted: Boolean, plantConfirmed: Boolean,
               candidates: List<Candidate>, threshold: Float = 0.80f): Diagnosis {
        if (!modelValidated || !qualityAccepted || !plantConfirmed ||
            !threshold.isFinite() || threshold !in 0f..1f || candidates.isEmpty() ||
            candidates.any { it.id.isBlank() || !it.confidence.isFinite() || it.confidence !in 0f..1f }) return Diagnosis.Unknown
        val sorted = candidates.sortedByDescending { it.confidence }
        if (sorted.first().id == "unknown" || sorted.first().confidence < threshold) return Diagnosis.Unknown
        return Diagnosis.Possible(sorted.filter { it.id != "unknown" }.take(3))
    }
    // No model installed: intentionally fail closed.
    fun withoutModel(): Diagnosis = assess(false, false, false, emptyList())
}
object TreatmentGate {
    fun canDisplayChemical(status: ReviewStatus, reviewer: String?, reviewedAt: String?,
                           source: String?, completeSafetyFields: Boolean): Boolean =
        status != ReviewStatus.UNVERIFIED && !reviewer.isNullOrBlank() &&
            !reviewedAt.isNullOrBlank() && !source.isNullOrBlank() && completeSafetyFields
}
