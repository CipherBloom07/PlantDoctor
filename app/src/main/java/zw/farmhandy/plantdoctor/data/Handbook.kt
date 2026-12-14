package zw.farmhandy.plantdoctor.data

import android.content.Context
import org.json.JSONObject

data class HandbookEntry(val kind: String,val signs: String,val explanation: String,
    val observation: String,val prevention: String,val sourceTitle: String,val sourceUrl: String)

/** Educational draft only. Never imports prescription or expert-approval fields. */
object Handbook {
    fun find(context: Context, cropId: String, problemName: String): HandbookEntry? = try {
        val kb=JSONObject(context.assets.open("knowledge_base.json").bufferedReader().use { it.readText() })
        val problems=kb.getJSONArray("problems")
        val matches=(0 until problems.length()).map { problems.getJSONObject(it) }
            .filter { it.getString("crop_id")==cropId && it.getString("name")==problemName }
        require(matches.size==1)
        val id=matches.single().getString("id")
        val pack=JSONObject(context.assets.open("handbook_education.json").bufferedReader().use { it.readText() })
        require(pack.getInt("schema_version")==1 && pack.getString("status")=="SOURCE_LINKED_DRAFT" &&
            pack.get("treatment_authorized")==false && pack.isNull("reviewer") && pack.isNull("reviewed_at"))
        val entries=pack.getJSONArray("entries")
        val rows=(0 until entries.length()).map { entries.getJSONObject(it) }.filter { it.getString("problem_id")==id }
        require(rows.size==1)
        val r=rows.single()
        require(r.getString("crop_id")==cropId && r.getString("status")=="SOURCE_LINKED_DRAFT" &&
            r.get("treatment_authorized")==false)
        fun field(key:String)=r.getString(key).also { require(it.isNotBlank() && it.length<=1000) }
        val url=field("source_url")
        require(url.startsWith("https://"))
        HandbookEntry(field("kind"),field("signs"),field("explanation"),field("observation"),
            field("prevention"),field("source_title"),url)
    } catch (_:Exception) { null }
}
