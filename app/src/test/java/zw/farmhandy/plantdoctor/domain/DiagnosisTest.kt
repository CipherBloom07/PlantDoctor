package zw.farmhandy.plantdoctor.domain
import org.junit.Assert.*
import org.junit.Test

class DiagnosisTest {
    @Test fun missingModelFailsClosed() { assertEquals(Diagnosis.Unknown, DiagnosisGate.withoutModel()) }
    @Test fun lowConfidenceRejected() {
        assertEquals(Diagnosis.Unknown, DiagnosisGate.assess(true, true, true, listOf(Candidate("a", .4f))))
    }
    @Test fun unclearPhotoRejected() {
        assertEquals(Diagnosis.Unknown, DiagnosisGate.assess(true, false, true, listOf(Candidate("a", .99f))))
    }
    @Test fun nonPlantRejected() {
        assertEquals(Diagnosis.Unknown, DiagnosisGate.assess(true, true, false, listOf(Candidate("a", .99f))))
    }
    @Test fun unknownAndInvalidRejected() {
        assertEquals(Diagnosis.Unknown, DiagnosisGate.assess(true, true, true, listOf(Candidate("unknown", .99f))))
        assertEquals(Diagnosis.Unknown, DiagnosisGate.assess(true, true, true, listOf(Candidate("a", Float.NaN))))
    }
    @Test fun candidatesSorted() {
        val r = DiagnosisGate.assess(true, true, true, listOf(Candidate("b", .2f), Candidate("a", .85f)))
        assertEquals("a", (r as Diagnosis.Possible).candidates.first().id)
    }
    @Test fun unverifiedChemicalNeverDisplayed() {
        assertFalse(TreatmentGate.canDisplayChemical(ReviewStatus.UNVERIFIED, "Reviewer", "2026-12-14", "Source", true))
        assertFalse(TreatmentGate.canDisplayChemical(ReviewStatus.VERIFIED_BY_AGRONOMIST, null, "2026-12-14", "Source", true))
        assertFalse(TreatmentGate.canDisplayChemical(ReviewStatus.VERIFIED_BY_AGRONOMIST, "Reviewer", "2026-12-14", "Source", false))
    }
}
