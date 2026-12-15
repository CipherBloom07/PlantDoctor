package zw.farmhandy.plantdoctor

import android.content.Context
import android.content.res.Configuration
import java.util.Locale

internal object AppLanguage {
    private const val PREF="mundawise_language"
    fun normalize(code:String?) = if(code=="sn") "sn" else "en"
    fun current(context:Context)=normalize(context.getSharedPreferences(PREF,Context.MODE_PRIVATE).getString("language","en"))
    fun save(context:Context,code:String):Boolean {
        require(code=="en" || code=="sn")
        return context.getSharedPreferences(PREF,Context.MODE_PRIVATE).edit().putString("language",code).commit()
    }
    fun localized(base:Context):Context {
        val configuration=Configuration(base.resources.configuration)
        configuration.setLocale(if(current(base)=="sn") Locale("sn","ZW") else Locale.ENGLISH)
        return base.createConfigurationContext(configuration)
    }
}
