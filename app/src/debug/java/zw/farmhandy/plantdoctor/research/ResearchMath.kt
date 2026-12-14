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
        require(logits.size in 2..4 && logits.all { it.isFinite() } && temperature.isFinite() && temperature in 0.25..8.0)
        val max = logits.maxOrNull()!!
        val e = logits.map { exp((it-max)/temperature) }
        val sum = e.sum()
        return e.map { it/sum }.toDoubleArray()
    }
}

/** Mirrors the validation-frozen Python research rule; never a field diagnosis. */
internal data class ResearchPolicy(val enabled: Boolean, val confidence: Double, val margin: Double) {
    init {
        require(confidence.isFinite() && confidence in 0.0..1.0)
        require(margin.isFinite() && margin in 0.0..1.0)
    }
    fun decision(scores: DoubleArray): Int {
        require(scores.size==4 && scores.all { it.isFinite() && it in 0.0..1.0 } &&
            kotlin.math.abs(scores.sum()-1.0)<=1e-5)
        val order=scores.indices.sortedByDescending { scores[it] }
        val first=order[0]
        return if(enabled && first in 0..1 && scores[first]>=confidence &&
            scores[first]-scores[order[1]]>=margin) first else -1
    }
}

/** Exact ordered contracts; never infer crop identity from output count alone. */
internal object ResearchLabels {
    val BEAN_BINARY = listOf("beans_healthy","beans_1")
    val BEAN_EXPANDED = BEAN_BINARY + listOf("angular_leaf_spot_research","nonplant_proxy")
    val MAIZE = listOf("maize_healthy","maize_streak_virus","maize_fall_armyworm_damage")
    val TOMATO = listOf("tomato_healthy","tomato_1","tomato_2")
    fun supported(labels: List<String>) = labels == BEAN_BINARY || labels == BEAN_EXPANDED || labels == MAIZE || labels == TOMATO
    fun scoreOnly(labels: List<String>) = labels == MAIZE || labels == TOMATO
}
