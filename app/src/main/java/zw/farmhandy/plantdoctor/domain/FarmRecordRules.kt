package zw.farmhandy.plantdoctor.domain

import java.text.SimpleDateFormat
import java.util.Locale
import java.util.Date

object FarmRecordRules {
    val kinds=listOf("planting","irrigation","fertiliser","pest_observation","disease_observation","weeding","harvest","other")
    val crops=listOf("maize","tomato","beans","potato","cabbage","other","unspecified")
    fun name(value:String)=value.trim().let { require(it.length in 1..80);it }
    fun location(value:String)=value.trim().also { require(it.length<=160) }
    fun notes(value:String)=value.trim().also { require(it.length<=1000) }
    fun area(value:String):Double? {
        val raw=value.trim()
        if(raw.isEmpty())return null
        require(raw.matches(Regex("[0-9]+(\\.[0-9]+)?")))
        return raw.toDouble().also{require(it.isFinite() && it>0.0 && it<=1_000_000.0)}
    }
    fun date(value:String):String {
        require(value.matches(Regex("[0-9]{4}-[0-9]{2}-[0-9]{2}")))
        val parser=SimpleDateFormat("yyyy-MM-dd",Locale.US).apply{isLenient=false}
        val parsed=parser.parse(value) ?: error("Invalid date")
        require(parser.format(parsed)==value && value>="1900-01-01" && value<=today())
        return value
    }
    fun today()=SimpleDateFormat("yyyy-MM-dd",Locale.US).format(Date())
}
