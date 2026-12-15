package zw.farmhandy.plantdoctor.data

import android.content.Context
import android.net.Uri
import android.util.AtomicFile
import android.util.Base64
import org.json.JSONObject
import zw.farmhandy.plantdoctor.BuildConfig
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.InputStream
import java.net.URI
import java.util.UUID

internal data class PackEntry(val problemId:String,val title:String,val body:String,val source:String,val revision:Int)
internal data class EducationPack(val version:Int,val entries:List<PackEntry>)
internal object EducationPacks {
    const val LIMIT=384*1024
    fun configured()=BuildConfig.EDUCATION_PUBLIC_KEY.isNotBlank()
    private fun bounded(stream:InputStream):ByteArray=stream.use{
        val out=ByteArrayOutputStream();val b=ByteArray(8192)
        while(true){val n=it.read(b);if(n<0)break;require(out.size()+n<=LIMIT);out.write(b,0,n)}
        out.toByteArray()
    }
    private fun keys(o:JSONObject)=o.keys().asSequence().toSet()
    private fun text(o:JSONObject,k:String,max:Int):String {
        val v=o.get(k);require(v is String && v.isNotBlank() && v.length<=max);return v
    }
    private fun integer(o:JSONObject,k:String):Int {
        val v=o.get(k);require(v is Int || v is Long)
        val n=(v as Number).toLong();require(n in 1..Int.MAX_VALUE.toLong());return n.toInt()
    }
    private fun known(context:Context):Set<String> {
        val kb=JSONObject(context.assets.open("knowledge_base.json").bufferedReader().use{it.readText()})
        val ps=kb.getJSONArray("problems")
        return (0 until ps.length()).map{ps.getJSONObject(it).getString("id")}.toSet()
    }
    private fun parse(context:Context,bytes:ByteArray):EducationPack {
        require(configured() && bytes.size in 1..LIMIT)
        val env=JSONObject(String(bytes,Charsets.UTF_8))
        require(keys(env)==setOf("algorithm","payload","signature") && env.getString("algorithm")=="RSA3072-SHA256")
        val raw=Base64.decode(text(env,"payload",350000),Base64.NO_WRAP)
        val sig=Base64.decode(text(env,"signature",1024),Base64.NO_WRAP)
        val key=Base64.decode(BuildConfig.EDUCATION_PUBLIC_KEY,Base64.NO_WRAP)
        require(PackCrypto.verify(key,raw,sig))
        val p=JSONObject(String(raw,Charsets.UTF_8))
        require(keys(p)==setOf("schema_version","version","language","status","treatment_authorized","diagnosis_authorized","entries"))
        require(integer(p,"schema_version")==1 && p.getString("language")=="en" &&
            p.getString("status")=="DEVELOPMENT_EDUCATION_ONLY" && p.get("treatment_authorized")==false && p.get("diagnosis_authorized")==false)
        val version=integer(p,"version")
        val arr=p.getJSONArray("entries");require(arr.length() in 1..20)
        val allowed=known(context);val seen=mutableSetOf<String>()
        val entries=(0 until arr.length()).map {
            val e=arr.getJSONObject(it)
            require(keys(e)==setOf("problem_id","title","body","source_url","review_id","review_revision"))
            val id=text(e,"problem_id",80);require(id in allowed && seen.add(id))
            val ref=text(e,"source_url",2083);val uri=URI(ref)
            require(uri.scheme=="https" && !uri.host.isNullOrBlank() && uri.userInfo==null)
            val reviewId=text(e,"review_id",36);require(UUID.fromString(reviewId).toString()==reviewId)
            PackEntry(id,text(e,"title",160),text(e,"body",8000),ref,integer(e,"review_revision"))
        }
        return EducationPack(version,entries)
    }
    private fun storage(context:Context)=AtomicFile(File(context.filesDir,"education_pack.json"))
    private fun previous(context:Context):EducationPack? {
        val f=storage(context)
        val input=try{f.openRead()}catch(e:java.io.FileNotFoundException){
            // If a prior file exists but is unreadable, do not treat it as absent.
            if(f.baseFile.exists() || File(f.baseFile.path+".bak").exists())throw e
            return null
        }
        return parse(context,bounded(input))
    }
    @Synchronized fun current(context:Context):EducationPack?=try{if(configured())previous(context)else null}catch(_:Exception){null}
    @Synchronized fun install(context:Context,uri:Uri):EducationPack {
        require(configured())
        val bytes=bounded(context.contentResolver.openInputStream(uri) ?: error("Cannot open file"))
        val incoming=parse(context,bytes)
        val old=previous(context)
        require(PackCrypto.newer(incoming.version,old?.version?:0))
        val file=storage(context);val stream=file.startWrite()
        try{stream.write(bytes);file.finishWrite(stream)}catch(e:Exception){file.failWrite(stream);throw e}
        return incoming
    }
    fun problem(context:Context,cropId:String,name:String):PackEntry? {
        return try {
            val kb=JSONObject(context.assets.open("knowledge_base.json").bufferedReader().use{it.readText()})
            val ps=kb.getJSONArray("problems")
            val id=(0 until ps.length()).map{ps.getJSONObject(it)}.single{
                it.getString("crop_id")==cropId && it.getString("name")==name
            }.getString("id")
            current(context)?.entries?.singleOrNull{it.problemId==id}
        }catch(_:Exception){null}
    }
}
