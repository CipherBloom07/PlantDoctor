package zw.farmhandy.plantdoctor.domain
import org.junit.Assert.*
import org.junit.Test

class ObservationFlowTest {
    @Test fun cropQuestionsAreDistinct() {
        assertEquals(6, Questionnaire.forCrop("maize").size)
        assertTrue(Questionnaire.forCrop("maize").contains("maize_whorl"))
        assertTrue(Questionnaire.forCrop("tomato").contains("tomato_fruit"))
        assertTrue(Questionnaire.forCrop("beans").contains("bean_pods"))
        assertEquals(4, Questionnaire.forCrop("potato").size)
    }
    @Test fun unsureIsNotConvertedToNo() {
        assertEquals(listOf("leaf_marks" to Answer.UNSURE), Questionnaire.summarize(listOf("leaf_marks"), listOf(Answer.UNSURE)))
    }
    @Test(expected = IllegalArgumentException::class) fun incompleteAnswersRejected() {
        Questionnaire.summarize(listOf("leaf_marks"), emptyList())
    }
    @Test fun photoChecks() {
        assertEquals(PhotoQuality.Result.TOO_SMALL, PhotoQuality.inspect(32, 32) { _, _ -> 120 })
        assertEquals(PhotoQuality.Result.DARK, PhotoQuality.inspect(128, 128) { _, _ -> 10 })
        assertEquals(PhotoQuality.Result.BRIGHT, PhotoQuality.inspect(128, 128) { _, _ -> 250 })
        assertEquals(PhotoQuality.Result.LOW_DETAIL, PhotoQuality.inspect(128, 128) { _, _ -> 120 })
        assertEquals(PhotoQuality.Result.PREVIEW_ACCEPTED, PhotoQuality.inspect(128, 128) { x, y -> if ((x+y)%2==0) 50 else 180 })
    }
}
