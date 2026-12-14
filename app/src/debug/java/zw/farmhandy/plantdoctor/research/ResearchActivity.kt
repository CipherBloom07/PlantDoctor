package zw.farmhandy.plantdoctor.research

import android.net.Uri
import android.os.Bundle
import android.graphics.Color
import android.widget.*
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import zw.farmhandy.plantdoctor.R

class ResearchActivity : ComponentActivity() {
    private var manifestUri: Uri? = null
    private var modelUri: Uri? = null
    private var photoUri: Uri? = null
    private lateinit var status: TextView
    private lateinit var runButton: Button
    private val pickers=mutableListOf<Button>()
    private var running=false
    private val manifestPicker=registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if(uri!=null) { manifestUri=uri; pickers[0].text=getString(R.string.research_selected,"Manifest"); update() }
    }
    private val modelPicker=registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if(uri!=null) { modelUri=uri; pickers[1].text=getString(R.string.research_selected,"Model"); update() }
    }
    private val imagePicker=registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if(uri!=null) { photoUri=uri; pickers[2].text=getString(R.string.research_selected,"Photo"); update() }
    }
    private fun dp(n:Int)=(n*resources.displayMetrics.density).toInt()
    override fun onCreate(savedInstanceState:Bundle?) {
        super.onCreate(savedInstanceState)
        val body=LinearLayout(this).apply {
            orientation=LinearLayout.VERTICAL
            setPadding(dp(18),dp(18),dp(18),dp(24))
            setBackgroundColor(Color.rgb(246,248,243))
        }
        val scroll=ScrollView(this).apply { addView(body); isFillViewport=true }
        ViewCompat.setOnApplyWindowInsetsListener(scroll) { v,insets ->
            val b=insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            v.setPadding(b.left,b.top,b.right,b.bottom);insets
        }
        setContentView(scroll);ViewCompat.requestApplyInsets(scroll)
        body.addView(TextView(this).apply {
            text=getString(R.string.research_launcher);textSize=25f;setTextColor(Color.rgb(23,87,56))
        })
        body.addView(TextView(this).apply {
            text=getString(R.string.research_warning);textSize=16f
            setPadding(0,dp(12),0,dp(16));setTextColor(Color.rgb(106,65,16))
        })
        fun picker(id:Int, action:()->Unit) {
            val b=Button(this).apply { setText(id);isAllCaps=false;minHeight=dp(52);setOnClickListener { action() } }
            pickers.add(b);body.addView(b)
        }
        picker(R.string.research_manifest) { manifestPicker.launch(arrayOf("*/*")) }
        picker(R.string.research_model) { modelPicker.launch(arrayOf("*/*")) }
        picker(R.string.research_photo) { imagePicker.launch(arrayOf("image/*")) }
        runButton=Button(this).apply {
            setText(R.string.research_run);isAllCaps=false;minHeight=dp(52);setOnClickListener { execute() }
        }
        body.addView(runButton)
        status=TextView(this).apply { setText(R.string.research_ready);textSize=16f;setPadding(0,dp(12),0,0) }
        body.addView(status);update()
    }
    private fun update() {
        runButton.isEnabled=!running && manifestUri!=null && modelUri!=null && photoUri!=null
        pickers.forEach { it.isEnabled=!running }
        if(!running) status.setText(R.string.research_ready)
    }
    private fun execute() {
        val manifest=manifestUri ?: return
        val model=modelUri ?: return
        val photo=photoUri ?: return
        running=true;update();status.setText(R.string.research_running)
        lifecycleScope.launch {
            val result=try {
                val r=withContext(Dispatchers.IO) { PilotRunner.run(contentResolver,manifest,model,photo) }
                val maize=r.labels==ResearchLabels.MAIZE
                val tomato=r.labels==ResearchLabels.TOMATO
                val header=when {
                    maize -> getString(R.string.research_maize_result,r.scores[0],r.scores[1],r.scores[2])
                    tomato -> getString(R.string.research_tomato_result,r.scores[0],r.scores[1],r.scores[2])
                    else -> getString(R.string.research_result,r.scores[0],r.scores[1])
                }
                val extra=if(r.labels==ResearchLabels.BEAN_EXPANDED) getString(R.string.research_extra,r.scores[2],r.scores[3]) else ""
                val decision=when {
                    maize -> getString(R.string.research_maize_withheld)
                    tomato -> getString(R.string.research_tomato_withheld)
                    !r.policyEnabled -> getString(R.string.research_policy_disabled)
                    r.decision==0 -> getString(R.string.research_candidate_healthy)
                    r.decision==1 -> getString(R.string.research_candidate_rust)
                    else -> getString(R.string.research_abstain)
                }
                header+extra+"\n"+decision+"\n"+getString(R.string.research_timing,r.milliseconds,r.endToEndMs,r.bytes)
            } catch(e:kotlinx.coroutines.CancellationException) {
                throw e
            } catch(e:Exception) {
                getString(R.string.research_failed,e.message ?: e.javaClass.simpleName)
            } catch(e:LinkageError) {
                getString(R.string.research_failed,"Native runtime unavailable")
            }
            running=false;update();status.text=result
        }
    }
}
