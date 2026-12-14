package zw.farmhandy.plantdoctor.research

import android.content.ContentResolver
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Matrix
import android.net.Uri
import androidx.exifinterface.media.ExifInterface
import org.json.JSONObject
import org.tensorflow.lite.DataType
import org.tensorflow.lite.Interpreter
import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.security.MessageDigest
import android.os.SystemClock

internal object PilotRunner {
    const val SIZE = 160
    const val MODEL_LIMIT = 9_999_999
    private val binaryLabels = listOf("beans_healthy","beans_1")
    private val expandedLabels = binaryLabels + listOf("angular_leaf_spot_research","nonplant_proxy")
    private data class Contract(val labels: List<String>, val temperature: Double, val policy: ResearchPolicy?)
    data class Result(val scores: DoubleArray, val milliseconds: Double, val bytes: Int,
        val endToEndMs: Double, val decision: Int, val policyEnabled: Boolean)
    private fun read(resolver: ContentResolver, uri: Uri, limit: Int): ByteArray {
        val input = resolver.openInputStream(uri) ?: error("Unable to open selected file")
        return input.use { source ->
            val out = ByteArrayOutputStream()
            val buffer = ByteArray(32*1024)
            while (true) {
                val n=source.read(buffer)
                if(n<0) break
                require(out.size() <= limit-n) { "File exceeds research size limit" }
                out.write(buffer,0,n)
            }
            out.toByteArray()
        }
    }
    private fun validate(meta: JSONObject, model: ByteArray): Contract {
        require(meta.getString("status")=="RESEARCH_ONLY_NOT_APPROVED" &&
            meta.get("app_install_allowed")==false && meta.get("model_size_target_met")==true) { "Not a supported research manifest" }
        val list=meta.getJSONArray("labels")
        val labels=(0 until list.length()).map { list.getString(it) }
        require(labels==binaryLabels || labels==expandedLabels) { "Wrong model labels or order" }
        val input=meta.getJSONObject("input")
        val shape=input.getJSONArray("shape")
        require(shape.length()==4 && listOf(1,SIZE,SIZE,3).indices.all { shape.getInt(it)==listOf(1,SIZE,SIZE,3)[it] })
        val range=input.getJSONArray("real_range")
        require(input.getString("color")=="RGB" && input.getString("dtype")=="int8" &&
            input.getString("resize")=="bilinear_stretch" && input.getString("orientation")=="EXIF corrected" &&
            range.length()==2 && range.getInt(0)==0 && range.getInt(1)==255)
        val output=meta.getJSONObject("output")
        require(output.getString("kind")=="logits" && output.getString("dtype")=="int8")
        val temperature=output.getDouble("temperature")
        require(temperature.isFinite() && temperature in 0.25..8.0)
        val hash=MessageDigest.getInstance("SHA-256").digest(model).joinToString("") { "%02x".format(it.toInt() and 255) }
        require(hash==meta.getString("sha256")) { "Model SHA-256 mismatch" }
        require(model.size>8 && String(model,4,4,Charsets.US_ASCII)=="TFL3") { "Invalid TFLite file header" }
        val policy=if(labels==expandedLabels) {
            val p=output.getJSONObject("research_policy")
            require(p.get("enabled") is Boolean && p.get("confidence") is Number && p.get("margin") is Number)
            ResearchPolicy(p.getBoolean("enabled"),p.getDouble("confidence"),p.getDouble("margin"))
        } else {
            require(!output.has("research_policy")) { "Unexpected binary policy" }
            null
        }
        return Contract(labels,temperature,policy)
    }
    private fun pixels(resolver: ContentResolver, uri: Uri): IntArray {
        val data=read(resolver,uri,24*1024*1024)
        val bounds=BitmapFactory.Options().apply { inJustDecodeBounds=true }
        BitmapFactory.decodeByteArray(data,0,data.size,bounds)
        require(bounds.outWidth>=160 && bounds.outHeight>=160 &&
            bounds.outWidth.toLong()*bounds.outHeight<=30_000_000) { "Unsupported image dimensions" }
        val orientation=ExifInterface(data.inputStream())
        var sample=1
        while(maxOf(bounds.outWidth,bounds.outHeight)/sample>1280) sample*=2
        val original=BitmapFactory.decodeByteArray(data,0,data.size,BitmapFactory.Options().apply {
            inSampleSize=sample; inPreferredConfig=Bitmap.Config.ARGB_8888
        }) ?: error("Invalid photograph")
        var upright=original
        var resized=original
        try {
            val matrix=Matrix()
            if(orientation.isFlipped) matrix.postScale(-1f,1f)
            matrix.postRotate(orientation.rotationDegrees.toFloat())
            if(!matrix.isIdentity) upright=Bitmap.createBitmap(original,0,0,original.width,original.height,matrix,true)
            resized=Bitmap.createScaledBitmap(upright,SIZE,SIZE,true)
            val result=IntArray(SIZE*SIZE)
            resized.getPixels(result,0,SIZE,0,0,SIZE,SIZE)
            return result
        } finally {
            if(resized!==upright && resized!==original) resized.recycle()
            if(upright!==original) upright.recycle()
            original.recycle()
        }
    }
    fun run(resolver: ContentResolver, manifestUri: Uri, modelUri: Uri, photoUri: Uri): Result {
        val overallStart=SystemClock.elapsedRealtimeNanos()
        val meta=JSONObject(String(read(resolver,manifestUri,64*1024),Charsets.UTF_8))
        val model=read(resolver,modelUri,MODEL_LIMIT)
        val contract=validate(meta,model)
        val count=contract.labels.size
        val data=ByteBuffer.allocateDirect(model.size).order(ByteOrder.nativeOrder())
        data.put(model).rewind()
        val rgb=pixels(resolver,photoUri)
        Interpreter(data,Interpreter.Options().setNumThreads(1).setUseNNAPI(false)).use { engine ->
            require(engine.inputTensorCount==1 && engine.outputTensorCount==1)
            val input=engine.getInputTensor(0)
            val output=engine.getOutputTensor(0)
            require(input.dataType()==DataType.INT8 && input.shape().contentEquals(intArrayOf(1,SIZE,SIZE,3)))
            require(output.dataType()==DataType.INT8 && output.shape().contentEquals(intArrayOf(1,count)))
            val iq=input.quantizationParams()
            val oq=output.quantizationParams()
            val src=ByteBuffer.allocateDirect(SIZE*SIZE*3).order(ByteOrder.nativeOrder())
            rgb.forEach { c ->
                src.put(ResearchMath.quantize(Color.red(c),iq.scale,iq.zeroPoint))
                src.put(ResearchMath.quantize(Color.green(c),iq.scale,iq.zeroPoint))
                src.put(ResearchMath.quantize(Color.blue(c),iq.scale,iq.zeroPoint))
            }
            src.rewind()
            val dst=ByteBuffer.allocateDirect(count).order(ByteOrder.nativeOrder())
            val start=SystemClock.elapsedRealtimeNanos()
            engine.run(src,dst)
            val ms=(SystemClock.elapsedRealtimeNanos()-start)/1_000_000.0
            dst.rewind()
            val logits=DoubleArray(count) { ResearchMath.dequantize(dst.get(),oq.scale,oq.zeroPoint) }
            val scores=ResearchMath.scores(logits,contract.temperature)
            val decision=contract.policy?.decision(scores) ?: -1
            val totalMs=(SystemClock.elapsedRealtimeNanos()-overallStart)/1_000_000.0
            return Result(scores,ms,model.size,totalMs,decision,contract.policy?.enabled==true)
        }
    }
}
