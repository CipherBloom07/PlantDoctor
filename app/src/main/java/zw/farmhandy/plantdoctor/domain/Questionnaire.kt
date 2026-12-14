package zw.farmhandy.plantdoctor.domain

enum class Answer { YES, NO, UNSURE }
object Questionnaire {
    private val common = listOf("leaf_marks", "yellowing", "holes", "wilting")
    fun forCrop(crop: String): List<String> = common + when (crop) {
        "maize" -> listOf("maize_stripes", "maize_whorl")
        "tomato" -> listOf("tomato_fruit", "tomato_lower")
        "beans" -> listOf("bean_pods", "bean_pattern")
        else -> emptyList()
    }
    fun summarize(questions: List<String>, answers: List<Answer>): List<Pair<String, Answer>> {
        require(questions.isNotEmpty() && questions.size == answers.size && questions.distinct().size == questions.size)
        return questions.zip(answers)
    }
}
