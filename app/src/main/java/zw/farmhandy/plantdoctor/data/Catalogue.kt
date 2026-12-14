package zw.farmhandy.plantdoctor.data

import android.content.Context
import org.json.JSONObject

data class Crop(val id: String, val name: String, val problems: List<String>)
object Catalogue {
    fun read(context: Context): List<Crop> {
        val root = JSONObject(context.assets.open("knowledge_base.json").bufferedReader().use { it.readText() })
        val crops = root.getJSONArray("crops")
        val problems = root.getJSONArray("problems")
        return (0 until crops.length()).map { i ->
            val c = crops.getJSONObject(i)
            val id = c.getString("id")
            Crop(id, c.getString("name"), (0 until problems.length()).map { problems.getJSONObject(it) }
                .filter { it.getString("crop_id") == id }.map { it.getString("name") })
        }
    }
}
