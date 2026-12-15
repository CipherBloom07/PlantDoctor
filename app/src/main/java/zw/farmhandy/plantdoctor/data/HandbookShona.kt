package zw.farmhandy.plantdoctor.data

import android.content.Context
import org.json.JSONObject

data class ShonaObservation(val signs:String,val observation:String)
object HandbookShona {
    fun find(context:Context,cropId:String,problemName:String):ShonaObservation?=try {
        val kb=JSONObject(context.assets.open("knowledge_base.json").bufferedReader().use{it.readText()})
        val ps=kb.getJSONArray("problems")
        val p=(0 until ps.length()).map{ps.getJSONObject(it)}.single{it.getString("crop_id")==cropId && it.getString("name")==problemName}
        val pack=JSONObject(context.assets.open("handbook_sn.json").bufferedReader().use{it.readText()})
        require(pack.getInt("schema_version")==1 && pack.getString("language")=="sn" &&
            pack.getString("status")=="DRAFT_TRANSLATION" && pack.isNull("reviewer") && pack.isNull("reviewed_at"))
        val es=pack.getJSONArray("entries")
        val row=(0 until es.length()).map{es.getJSONObject(it)}.single{it.getString("problem_id")==p.getString("id") && it.getString("crop_id")==cropId}
        fun field(key:String)=row.getString(key).also{require(it.isNotBlank() && it.length<=1000)}
        ShonaObservation(field("signs"),field("observation"))
    }catch(_:Exception){null}
}
