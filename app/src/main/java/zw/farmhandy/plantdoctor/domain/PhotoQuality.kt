package zw.farmhandy.plantdoctor.domain

import kotlin.math.abs

// Conservative preview heuristics only: not a blur detector or a plant classifier.
object PhotoQuality {
    enum class Result { TOO_SMALL, DARK, BRIGHT, LOW_DETAIL, PREVIEW_ACCEPTED }
    fun inspect(width: Int, height: Int, luminance: (Int, Int) -> Int): Result {
        if (width < 96 || height < 96) return Result.TOO_SMALL
        val n = 48
        var sum = 0L
        var edge = 0L
        var pairs = 0
        val previous = IntArray(n)
        for (y in 0 until n) {
            var left = 0
            for (x in 0 until n) {
                val value = luminance((x.toLong() * (width - 1) / (n - 1)).toInt(),
                    (y.toLong() * (height - 1) / (n - 1)).toInt()).coerceIn(0, 255)
                sum += value
                if (x > 0) { edge += abs(value - left); pairs++ }
                if (y > 0) { edge += abs(value - previous[x]); pairs++ }
                left = value; previous[x] = value
            }
        }
        val mean = sum.toDouble() / (n * n)
        if (mean < 30) return Result.DARK
        if (mean > 235) return Result.BRIGHT
        if (edge.toDouble() / pairs < 3.0) return Result.LOW_DETAIL
        return Result.PREVIEW_ACCEPTED
    }
}
