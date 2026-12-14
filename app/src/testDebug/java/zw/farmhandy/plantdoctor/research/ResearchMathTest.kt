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
    @Test(expected=IllegalArgumentException::class) fun invalidQuantizationRejected() {
        ResearchMath.quantize(100,0f,0)
    }
    @Test(expected=IllegalArgumentException::class) fun invalidTemperatureRejected() {
        ResearchMath.scores(doubleArrayOf(0.0,1.0),Double.NaN)
    }
}
