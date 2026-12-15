package zw.farmhandy.plantdoctor.sync

import org.json.JSONObject
import java.net.URI
import javax.net.ssl.HttpsURLConnection
import java.io.ByteArrayOutputStream

internal object SyncEndpoint {
    fun normalize(value:String):String {
        val u=URI(value.trim())
        require(u.scheme=="https" && !u.host.isNullOrBlank() && u.userInfo==null && u.query==null && u.fragment==null)
        require(u.path.isNullOrEmpty() || u.path=="/")
        require(u.port==-1 || u.port in 1..65535)
        return URI("https",null,u.host.lowercase(java.util.Locale.ROOT),if(u.port==443)-1 else u.port,null,null,null).toASCIIString()
    }
}
internal class SyncHttpError(val status:Int):Exception("HTTP "+status)
internal class SyncConflict:Exception("Conflict; local data preserved")
internal class SyncHttp(private val endpoint:String,private val token:String) {
    init { require(token.matches(Regex("mw_[A-Za-z0-9_-]{43}"))) }
    fun get(path:String)=request(path,null)
    fun post(path:String,body:JSONObject)=request(path,body)
    private fun request(path:String,body:JSONObject?):JSONObject {
        require(path=="/v1/account" || path=="/v1/sync/push" || path.matches(Regex("/v1/sync/pull\\?after=[0-9]+&limit=50")))
        val c=URI(endpoint+path).toURL().openConnection() as HttpsURLConnection
        try {
            c.instanceFollowRedirects=false;c.connectTimeout=10000;c.readTimeout=15000
            c.useCaches=false
            c.setRequestProperty("Authorization","Bearer "+token)
            c.setRequestProperty("Accept","application/json")
            c.setRequestProperty("Cache-Control","no-store")
            if(body!=null){
                val data=body.toString().toByteArray(Charsets.UTF_8)
                require(data.size<=256*1024)
                c.requestMethod="POST";c.doOutput=true
                c.setRequestProperty("Content-Type","application/json")
                c.setFixedLengthStreamingMode(data.size)
                c.outputStream.use{it.write(data)}
            }
            val status=c.responseCode
            if(status!=200)throw SyncHttpError(status)
            val out=ByteArrayOutputStream()
            c.inputStream.use{input->
                val buffer=ByteArray(8192)
                while(true){val n=input.read(buffer);if(n<0)break
                    require(out.size()+n<=512*1024);out.write(buffer,0,n)}
            }
            return JSONObject(String(out.toByteArray(),Charsets.UTF_8))
        }finally{c.disconnect()}
    }
}
