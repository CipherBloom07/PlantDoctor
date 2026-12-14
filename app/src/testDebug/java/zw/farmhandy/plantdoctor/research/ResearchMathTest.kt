package zw.farmhandy.plantdoctor.research
import org.junit.Assert.*
import org.junit.Test
class ResearchMathTest {
    @Test fun signedInt8AndClamping() {
        assertEquals((-128).toByte(),ResearchMath.quantize(0,1f,-128))
        assertEquals(127.toByte(),ResearchMath.quantize(255,1f,-128))
        assertEquals(127.toByte(),ResearchMath.quantize(255,.5f,0))
        assertEquals(2.0,ResearchMath.dequantize(4,.5f,0),1e-9)
    }
    @Test fun stableSoftmax() {
        val scores=ResearchMath.scores(doubleArrayOf(1000.0,1000.0),1.0)
        assertEquals(.5,scores[0],1e-9)
        assertEquals(1.0,scores.sum(),1e-9)
    }
    @Test fun maizeContractAndThreeClassScores() {
        assertTrue(ResearchLabels.supported(ResearchLabels.MAIZE))
        assertTrue(ResearchLabels.supported(ResearchLabels.BEAN_BINARY))
        assertTrue(ResearchLabels.supported(ResearchLabels.BEAN_EXPANDED))
        assertFalse(ResearchLabels.supported(ResearchLabels.MAIZE.reversed()))
        assertFalse(ResearchLabels.supported(listOf("maize_healthy","beans_1","maize_streak_virus")))
        val scores=ResearchMath.scores(doubleArrayOf(0.0,1.0,2.0),1.0)
        assertEquals(3,scores.size)
        assertEquals(1.0,scores.sum(),1e-9)
        assertTrue(scores[2]>scores[1] && scores[1]>scores[0])
    }
    @Test fun tomatoContractNeverConfusedWithMaize() {
        assertTrue(ResearchLabels.supported(ResearchLabels.TOMATO))
        assertFalse(ResearchLabels.supported(ResearchLabels.TOMATO.reversed()))
        assertFalse(ResearchLabels.supported(listOf("tomato_healthy","maize_streak_virus","tomato_2")))
        assertNotEquals(ResearchLabels.MAIZE,ResearchLabels.TOMATO)
        assertTrue(ResearchLabels.scoreOnly(ResearchLabels.TOMATO))
        assertTrue(ResearchLabels.scoreOnly(ResearchLabels.MAIZE))
        assertFalse(ResearchLabels.scoreOnly(ResearchLabels.BEAN_EXPANDED))
    }
    @Test fun fourClassSoftmaxAndFrozenPolicy() {
        assertEquals(1.0,ResearchMath.scores(doubleArrayOf(1.0,2.0,3.0,4.0),1.0).sum(),1e-9)
        val p=ResearchPolicy(true,.8,.2)
        assertEquals(0,p.decision(doubleArrayOf(.95,.02,.02,.01)))
        assertEquals(1,p.decision(doubleArrayOf(.02,.95,.02,.01)))
        assertEquals(-1,p.decision(doubleArrayOf(.01,.01,.97,.01)))
        assertEquals(-1,p.decision(doubleArrayOf(.01,.01,.01,.97)))
        assertEquals(-1,p.decision(doubleArrayOf(.49,.48,.02,.01)))
        assertEquals(-1,ResearchPolicy(false,1.0,1.0).decision(doubleArrayOf(1.0,0.0,0.0,0.0)))
    }
    @Test(expected=IllegalArgumentException::class) fun invalidPolicyRejected() {
        ResearchPolicy(true,Double.NaN,.2)
    }
    @Test(expected=IllegalArgumentException::class) fun invalidQuantizationRejected() {
        ResearchMath.quantize(100,0f,0)
    }
    @Test(expected=IllegalArgumentException::class) fun invalidTemperatureRejected() {
        ResearchMath.scores(doubleArrayOf(0.0,1.0),Double.NaN)
    }
}
