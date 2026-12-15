package zw.farmhandy.plantdoctor

import android.content.Context
import android.speech.tts.TextToSpeech
import java.util.UUID

/** Uses only voices reported installed and not network-required by the device's TTS engine. */
internal class OfflineSpeech(context:Context) {
    private val appContext=context.applicationContext
    enum class Result { STARTED, PREPARING, UNAVAILABLE }
    @Volatile private var ready=false
    @Volatile private var initialized=false
    private var engine:TextToSpeech?=null
    fun speak(value:String,code:String):Result {
        if(value.isBlank() || value.length>TextToSpeech.getMaxSpeechInputLength()) return Result.UNAVAILABLE
        if(engine==null) {
            try {
                engine=TextToSpeech(appContext) { status ->
                    ready=status==TextToSpeech.SUCCESS; initialized=true
                }
            } catch (_:Exception) { return Result.UNAVAILABLE }
            return Result.PREPARING
        }
        if(!initialized) return Result.PREPARING
        if(!ready) return Result.UNAVAILABLE
        return try {
            val tts=engine ?: return Result.UNAVAILABLE
            val language=AppLanguage.normalize(code)
            val voice=tts.voices.orEmpty().filter {
                it.locale.language==language && !it.isNetworkConnectionRequired &&
                    !it.features.orEmpty().contains(TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED)
            }.sortedWith(compareByDescending<android.speech.tts.Voice> { it.locale.country=="ZW" }.thenBy { it.name }).firstOrNull()
                ?: return Result.UNAVAILABLE
            if(tts.setVoice(voice)!=TextToSpeech.SUCCESS || tts.voice?.name!=voice.name) return Result.UNAVAILABLE
            if(tts.speak(value,TextToSpeech.QUEUE_FLUSH,null,UUID.randomUUID().toString())==TextToSpeech.SUCCESS) Result.STARTED else Result.UNAVAILABLE
        } catch (_:Exception) { Result.UNAVAILABLE }
    }
    fun stop() { try { engine?.stop() } catch (_:Exception) {} }
    fun close() { stop(); engine?.shutdown();engine=null;ready=false;initialized=false }
}
