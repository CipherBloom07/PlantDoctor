package zw.farmhandy.plantdoctor.research

import kotlin.math.exp
import kotlin.math.round

internal object ResearchMath {
    fun quantize(value: Int, scale: Float, zero: Int): Byte {
        require(value in 0..255 && scale.isFinite() && scale > 0f && zero in -128..127)
        return round(value.toDouble()/scale+zero).coerceIn(-128.0,127.0).toInt().toByte()
    }
    fun dequantize(value: Byte, scale: Float, zero: Int): Double {
        require(scale.isFinite() && scale > 0f && zero in -128..127)
        return (value.toInt()-zero)*scale.toDouble()
    }
    fun scores(logits: DoubleArray, temperature: Double): DoubleArray {
        require(logits.size == 2 && logits.all { it.isFinite() } && temperature.isFinite() && temperature in 0.25..8.0)
        val max = logits.maxOrNull()!!
        val e = logits.map { exp((it-max)/temperature) }
        val sum = e.sum()
        return e.map { it/sum }.toDoubleArray()
    }
}
