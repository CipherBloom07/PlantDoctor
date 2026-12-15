package zw.farmhandy.plantdoctor

import android.app.AlertDialog
import android.content.ActivityNotFoundException
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.content.res.ColorStateList
import android.view.Gravity
import android.view.ViewGroup
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import android.net.Uri
import android.os.Bundle
import android.view.View
import android.widget.*
import androidx.activity.ComponentActivity
import androidx.activity.result.contract.ActivityResultContracts
import androidx.lifecycle.lifecycleScope
import androidx.room.Room
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import zw.farmhandy.plantdoctor.data.*
import zw.farmhandy.plantdoctor.domain.*
import java.text.DateFormat
import java.util.Date

class MainActivity : ComponentActivity() {
    private lateinit var speech: OfflineSpeech
    private var packGeneration=-1
    private val packPicker=registerForActivityResult(ActivityResultContracts.OpenDocument()){uri->
        if(uri!=null && currentScreen=="educationPacks" && generation==packGeneration){
            val request=generation
            lifecycleScope.launch {
                val result=try{
                    val p=withContext(Dispatchers.IO){EducationPacks.install(this@MainActivity,uri)}
                    getString(R.string.pack_installed,p.version,p.entries.size)
                }catch(e:kotlinx.coroutines.CancellationException){throw e}
                catch(_:Exception){getString(R.string.pack_refused)}
                if(generation==request){Toast.makeText(this@MainActivity,result,Toast.LENGTH_LONG).show();educationPacks()}
            }
        }
    }
    override fun attachBaseContext(newBase: android.content.Context) {
        super.attachBaseContext(AppLanguage.localized(newBase))
    }
    private fun cropName(crop: Crop): String = getString(when(crop.id) {
        "maize" -> R.string.crop_maize
        "tomato" -> R.string.crop_tomato
        "beans" -> R.string.crop_beans
        "potato" -> R.string.crop_potato
        "cabbage" -> R.string.crop_cabbage
        else -> error("Unknown crop")
    })
    private fun chooseLanguage(code: String) {
        if (AppLanguage.current(this) != code) {
            if (AppLanguage.save(this,code)) { speech.stop(); recreate() }
            else toast(R.string.save_error)
        } else home()
    }
    private fun speak(value: String) {
        when(speech.speak(value,AppLanguage.current(this))) {
            OfflineSpeech.Result.STARTED -> Unit
            OfflineSpeech.Result.PREPARING -> toast(R.string.speech_preparing)
            OfflineSpeech.Result.UNAVAILABLE -> toast(R.string.speech_unavailable)
        }
    }
    override fun onStop() {
        if (::speech.isInitialized) speech.stop()
        super.onStop()
    }
    override fun onDestroy() {
        if (::speech.isInitialized) speech.close()
        super.onDestroy()
    }
    private lateinit var panel: LinearLayout
    private lateinit var db: FarmDatabase
    private lateinit var crops: List<Crop>
    private var preview: ImageView? = null
    private var currentScreen = "home"
    private val ink = Color.rgb(24, 52, 39)
    private val green = Color.rgb(23, 87, 56)
    private val muted = Color.rgb(78, 99, 85)
    private val paper = Color.rgb(246, 248, 243)
    private val white = Color.WHITE
    private var generation = 0
    private var backAction: (() -> Unit)? = null
    private var photoStatus: TextView? = null
    private var photoGeneration = -1
    private val camera = registerForActivityResult(ActivityResultContracts.TakePicturePreview()) { bitmap ->
        if (bitmap != null && currentScreen == "doctor" && generation == photoGeneration) showPhoto(bitmap)
    }
    private val gallery = registerForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) lifecycleScope.launch {
            val request = photoGeneration
            val bitmap = withContext(Dispatchers.IO) { decodeThumbnail(uri) }
            if (currentScreen == "doctor" && generation == request) {
                if (bitmap == null) toast(R.string.photo_error) else showPhoto(bitmap)
            }
        }
    }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        speech = OfflineSpeech(this)
        db = DatabaseProvider.get(applicationContext)
        crops = Catalogue.read(this)
        window.statusBarColor = Color.rgb(23, 66, 45)
        window.navigationBarColor = Color.rgb(23, 66, 45)
        onBackPressedDispatcher.addCallback(this, object : androidx.activity.OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (currentScreen == "home") { isEnabled = false; onBackPressedDispatcher.onBackPressed(); isEnabled = true }
                else backAction?.invoke() ?: home()
            }
        })
        home()
    }
    private fun dp(n: Int) = (n * resources.displayMetrics.density).toInt()
    private fun toast(id: Int) = Toast.makeText(this, id, Toast.LENGTH_SHORT).show()
    private fun shape(fill: Int, radius: Int = 16, stroke: Int? = null) = GradientDrawable().apply {
        setColor(fill); cornerRadius = dp(radius).toFloat()
        if (stroke != null) setStroke(dp(1), stroke)
    }
    private fun label(value: String, size: Int = 16, bold: Boolean = false, colour: Int = ink) =
        TextView(this).apply {
            text = value; textSize = size.toFloat(); setTextColor(colour)
            if (bold) typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
            setLineSpacing(dp(3).toFloat(), 1f)
        }
    private fun add(view: View, margin: Int = 10) {
        panel.addView(view, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(margin) })
    }
    private fun screen(key: String, title: Int, back: (() -> Unit)? = { home() }) {
        speech.stop()
        generation++
        currentScreen = key; backAction = back; preview = null; photoStatus = null
        val frame = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; setBackgroundColor(paper)
        }
        ViewCompat.setOnApplyWindowInsetsListener(frame) { v, insets ->
            val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            v.setPadding(bars.left, bars.top, bars.right, bars.bottom); insets
        }
        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL
            setPadding(dp(16), dp(12), dp(16), dp(12)); setBackgroundColor(green)
        }
        if (key != "home") {
            val nav = Button(this).apply {
                text = getString(R.string.back_short); isAllCaps = false
                setTextColor(white); background = shape(Color.rgb(38, 110, 72), 12)
                minHeight = dp(48); minimumWidth = dp(64)
                setOnClickListener { backAction?.invoke() ?: home() }
            }
            header.addView(nav, LinearLayout.LayoutParams(-2, -2).apply { marginEnd = dp(12) })
        }
        header.addView(label(getString(title), 21, true, white), LinearLayout.LayoutParams(0, -2, 1f))
        frame.addView(header)
        panel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; setPadding(dp(18), dp(18), dp(18), dp(24))
        }
        frame.addView(ScrollView(this).apply { isFillViewport = true; addView(panel) }, LinearLayout.LayoutParams(-1, 0, 1f))
        setContentView(frame); ViewCompat.requestApplyInsets(frame)
        val notice = label(getString(R.string.prototype), 12, true, Color.rgb(107, 71, 16)).apply {
            background = shape(Color.rgb(255, 242, 209), 12); setPadding(dp(12), dp(10), dp(12), dp(10))
        }
        add(notice, 16)
    }
    private fun text(value: String, size: Int = 16, bold: Boolean = false) {
        add(label(value, size, bold), 10)
    }
    private fun button(label: Int, action: () -> Unit) = button(getString(label), action)
    private fun button(label: String, action: () -> Unit) {
        add(Button(this).apply {
            text = label; isAllCaps = false; minHeight = dp(52)
            setTextColor(white); background = shape(green, 12)
            setPadding(dp(14), dp(12), dp(14), dp(12))
            setOnClickListener { action() }
        })
    }
    private fun card(title: String, description: String, icon: Int, primary: Boolean = false, action: () -> Unit) {
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL
            background = shape(if (primary) green else white, 18, if (primary) null else Color.rgb(218, 228, 218))
            setPadding(dp(16), dp(18), dp(16), dp(18)); minimumHeight = dp(86)
            isClickable = true; isFocusable = true
            contentDescription = "$title. $description"
            setOnClickListener { action() }
        }
        val picture = ImageView(this).apply {
            setImageResource(icon); imageTintList = ColorStateList.valueOf(if (primary) white else green)
            background = shape(if (primary) Color.rgb(44, 116, 78) else Color.rgb(229, 240, 228), 12)
            setPadding(dp(10), dp(10), dp(10), dp(10)); importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO
        }
        card.addView(picture, LinearLayout.LayoutParams(dp(50), dp(50)).apply { marginEnd = dp(14) })
        val body = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL; importantForAccessibility = View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
            addView(label(title, 19, true, if (primary) white else ink))
            addView(label(description, 14, false, if (primary) Color.rgb(224, 241, 229) else muted).apply { setPadding(0, dp(5), 0, 0) })
        }
        card.addView(body, LinearLayout.LayoutParams(0, -2, 1f)); add(card, 12)
    }
    private fun home() {
        screen("home", R.string.app_name, null)
        text(getString(R.string.offline_label), 13, true)
        text(getString(R.string.subtitle), 26, true)
        card(getString(R.string.doctor), getString(R.string.doctor_description), R.drawable.ic_scan, true) { chooseCrop(true) }
        card(getString(R.string.handbook), getString(R.string.handbook_description), R.drawable.ic_book) { chooseCrop(false) }
        card(getString(R.string.farm_records), getString(R.string.farm_records_desc), R.drawable.ic_leaf) { farmRecords() }
        card(getString(R.string.history), getString(R.string.history_description), R.drawable.ic_history) { history() }
        card(getString(R.string.language), getString(R.string.language_description), R.drawable.ic_language) { language() }
        text(getString(R.string.data_local), 13)
    }
    private fun formInput(title:Int,value:String="",limit:Int=80,multiline:Boolean=false,decimal:Boolean=false):EditText {
        text(getString(title),15,true)
        return EditText(this).apply {
            setText(value);hint=getString(title);setSingleLine(!multiline)
            inputType=when {
                decimal -> android.text.InputType.TYPE_CLASS_NUMBER or android.text.InputType.TYPE_NUMBER_FLAG_DECIMAL
                multiline -> android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE
                else -> android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES
            }
            filters=arrayOf(android.text.InputFilter.LengthFilter(limit))
            setPadding(dp(12),dp(10),dp(12),dp(10))
            minHeight=dp(if(multiline) 100 else 52)
            background=shape(white,12,Color.rgb(218,228,218))
            add(this)
        }
    }
    private fun formChoice(title:Int,values:List<String>):Spinner {
        text(getString(title),15,true)
        return Spinner(this).apply {
            adapter=ArrayAdapter(this@MainActivity,android.R.layout.simple_spinner_dropdown_item,values)
            minimumHeight=dp(52);add(this)
        }
    }
    private fun farmReadError(request:Int) {
        if(generation==request) text(getString(R.string.history_error))
    }
    private fun farmRecords() {
        screen("farms",R.string.farm_records)
        text(getString(R.string.farm_local_notice),14)
        button(R.string.sync_title){syncScreen()}
        button(R.string.farm_add){farmForm(null)}
        val request=generation
        lifecycleScope.launch {
            val list=try { db.farms().farms() } catch(e:kotlinx.coroutines.CancellationException){throw e} catch(_:Exception){farmReadError(request);return@launch}
            if(generation!=request)return@launch
            if(list.isEmpty())text(getString(R.string.farm_none))
            list.forEach { farm ->
                card(farm.name,farm.location.ifBlank{getString(R.string.farm_no_location)},R.drawable.ic_leaf){farmDetails(farm.id)}
            }
        }
    }
    private fun syncScreen() {
        screen("sync",R.string.sync_title){farmRecords()}
        text(getString(R.string.sync_notice),15)
        val request=generation
        lifecycleScope.launch {
            val binding=try{db.sync().binding()}catch(e:kotlinx.coroutines.CancellationException){throw e}catch(_:Exception){farmReadError(request);return@launch}
            if(generation!=request)return@launch
            val endpoint=formInput(R.string.sync_endpoint,binding?.endpoint.orEmpty(),256)
            endpoint.inputType=android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_URI
            endpoint.isEnabled=binding==null
            if(binding!=null)text(getString(R.string.sync_bound,binding.accountId),13)
            val token=formInput(R.string.sync_token,limit=100)
            token.inputType=android.text.InputType.TYPE_CLASS_TEXT or android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD
            token.isSaveEnabled=false
            if(android.os.Build.VERSION.SDK_INT>=26)token.importantForAutofill=View.IMPORTANT_FOR_AUTOFILL_NO
            val consent=CheckBox(this@MainActivity).apply{setText(R.string.sync_consent);isChecked=false;add(this)}
            val status=label(getString(R.string.sync_idle),14);add(status)
            var running=false
            button(R.string.sync_run) {
                if(running)return@button
                if(!consent.isChecked){toast(R.string.sync_consent_required);return@button}
                val url=endpoint.text.toString()
                val credential=token.text.toString().trim()
                if(credential.isBlank()){toast(R.string.sync_input_error);return@button}
                token.text.clear()
                running=true
                status.setText(R.string.sync_running)
                lifecycleScope.launch {
                    val result=try {
                        val r=zw.farmhandy.plantdoctor.sync.FarmSync(db).run(url,credential,binding==null)
                        getString(if(r.more)R.string.sync_more else R.string.sync_success,r.pushed,r.pulled)
                    }catch(e:kotlinx.coroutines.CancellationException){throw e}
                    catch(_:zw.farmhandy.plantdoctor.sync.SyncConflict){getString(R.string.sync_conflict)}
                    catch(e:zw.farmhandy.plantdoctor.sync.SyncHttpError){
                        if(e.status==409)getString(R.string.sync_conflict)
                        else getString(R.string.sync_http_error,e.status)
                    }catch(_:IllegalArgumentException){getString(R.string.sync_input_error)}
                    catch(_:Exception){getString(R.string.sync_failed)}
                    running=false
                    if(generation==request){status.text=result;endpoint.isEnabled=false}
                }
            }
        }
    }
    private fun farmForm(existing:FarmProfile?) {
        screen("farmForm",if(existing==null)R.string.farm_add else R.string.farm_edit) { if(existing==null) farmRecords() else farmDetails(existing.id) }
        val name=formInput(R.string.farm_name,existing?.name.orEmpty())
        val loc=formInput(R.string.farm_location,existing?.location.orEmpty(),160)
        var saving=false
        button(R.string.farm_save) {
            if(saving)return@button
            val n:String;val l:String
            try { n=FarmRecordRules.name(name.text.toString());l=FarmRecordRules.location(loc.text.toString()) }
            catch(_:IllegalArgumentException){toast(R.string.farm_invalid);return@button}
            saving=true;val request=generation
            lifecycleScope.launch {
                try {
                    val value=existing?.copy(name=n,location=l,updatedAt=System.currentTimeMillis()) ?: FarmProfile(name=n,location=l)
                    if(existing==null)db.farms().insertFarm(value) else check(db.farms().updateFarm(value)==1)
                    if(generation==request){toast(R.string.saved);farmDetails(value.id)}
                }catch(e:kotlinx.coroutines.CancellationException){throw e}catch(_:Exception){saving=false;if(generation==request)toast(R.string.save_error)}
            }
        }
    }
    private fun farmDetails(id:String) {
        screen("farmDetails",R.string.farm_records){farmRecords()}
        val request=generation
        lifecycleScope.launch {
            val data=try{val farm=db.farms().farm(id) ?: error("Farm missing");farm to db.farms().fields(id)}
                catch(e:kotlinx.coroutines.CancellationException){throw e}catch(_:Exception){farmReadError(request);return@launch}
            if(generation!=request)return@launch
            val (farm,fields)=data
            text(farm.name,26,true);text(farm.location.ifBlank{getString(R.string.farm_no_location)})
            button(R.string.farm_edit){farmForm(farm)}
            text(getString(R.string.farm_fields),20,true)
            button(R.string.field_add){fieldForm(id,null)}
            if(fields.isEmpty())text(getString(R.string.field_none))
            fields.forEach { field ->
                card(field.name,field.areaHa?.let{getString(R.string.field_area_value,it)} ?: getString(R.string.field_no_area),R.drawable.ic_leaf){fieldDetails(field.id)}
            }
        }
    }
    private fun fieldForm(farmId:String,existing:FarmField?) {
        screen("fieldForm",if(existing==null)R.string.field_add else R.string.field_edit){if(existing==null)farmDetails(farmId) else fieldDetails(existing.id)}
        val name=formInput(R.string.field_name,existing?.name.orEmpty())
        val area=formInput(R.string.field_area,existing?.areaHa?.let{java.math.BigDecimal.valueOf(it).stripTrailingZeros().toPlainString()}.orEmpty(),20,decimal=true)
        var saving=false
        button(R.string.farm_save){
            if(saving)return@button
            val n:String;val ha:Double?
            try{n=FarmRecordRules.name(name.text.toString());ha=FarmRecordRules.area(area.text.toString().replace(',','.'))}
            catch(_:IllegalArgumentException){toast(R.string.farm_invalid);return@button}
            saving=true;val request=generation
            lifecycleScope.launch {
                try{
                    val value=existing?.copy(name=n,areaHa=ha,updatedAt=System.currentTimeMillis()) ?: FarmField(farmId=farmId,name=n,areaHa=ha)
                    if(existing==null)db.farms().insertField(value) else check(db.farms().updateField(value)==1)
                    if(generation==request){toast(R.string.saved);fieldDetails(value.id)}
                }catch(e:kotlinx.coroutines.CancellationException){throw e}catch(_:Exception){saving=false;if(generation==request)toast(R.string.save_error)}
            }
        }
    }
    private fun activityName(kind:String)=getString(when(kind){
        "planting"->R.string.activity_planting;"irrigation"->R.string.activity_irrigation
        "fertiliser"->R.string.activity_fertiliser;"pest_observation"->R.string.activity_pest
        "disease_observation"->R.string.activity_disease;"weeding"->R.string.activity_weeding
        "harvest"->R.string.activity_harvest;else->R.string.activity_other
    })
    private fun recordCropName(id:String):String = crops.find{it.id==id}?.let{cropName(it)}
        ?: getString(if(id=="other")R.string.activity_other else R.string.activity_unspecified)
    private fun fieldDetails(id:String) {
        screen("fieldDetails",R.string.farm_fields){farmRecords()}
        val request=generation
        lifecycleScope.launch {
            val field:FarmField;val activities:List<FarmActivity>;val observations:List<Observation>
            try{
                field=db.farms().field(id) ?: error("Field missing")
                activities=db.farms().activities(id);observations=db.observations().forField(id)
            }catch(e:kotlinx.coroutines.CancellationException){throw e}catch(_:Exception){farmReadError(request);return@launch}
            if(generation!=request)return@launch
            backAction={farmDetails(field.farmId)}
            text(field.name,26,true)
            text(field.areaHa?.let{getString(R.string.field_area_value,it)} ?: getString(R.string.field_no_area))
            button(R.string.field_edit){fieldForm(field.farmId,field)}
            text(getString(R.string.field_activities),20,true)
            button(R.string.activity_add){activityForm(field)}
            text(getString(R.string.farm_recent_limit),13)
            if(activities.isEmpty())text(getString(R.string.activity_none))
            activities.forEach{ a ->
                text(getString(R.string.activity_row,a.eventDate,activityName(a.kind),recordCropName(a.cropId)),16,true)
                if(a.notes.isNotBlank())text(a.notes,15)
            }
            text(getString(R.string.field_observations),20,true)
            if(observations.isEmpty())text(getString(R.string.no_history))
            observations.forEach{ o ->
                text(getString(R.string.history_entry,o.crop,DateFormat.getDateTimeInstance().format(Date(o.createdAt)),
                    o.signs.ifBlank{getString(R.string.no_signs)},getString(R.string.unconfirmed)),15)
            }
        }
    }
    private fun activityForm(field:FarmField) {
        screen("activityForm",R.string.activity_add){fieldDetails(field.id)}
        text(field.name,22,true)
        text(getString(R.string.activity_record_only),14)
        val kind=formChoice(R.string.activity_kind,FarmRecordRules.kinds.map{activityName(it)})
        val crop=formChoice(R.string.crop,FarmRecordRules.crops.map{recordCropName(it)})
        crop.setSelection(FarmRecordRules.crops.indexOf("unspecified"))
        text(getString(R.string.activity_date),15,true)
        var eventDate=FarmRecordRules.today()
        val dateLabel=label(eventDate,17,true);add(dateLabel)
        button(R.string.activity_choose_date){
            val parts=eventDate.split("-").map{it.toInt()}
            android.app.DatePickerDialog(this,{_,y,m,d->
                eventDate=String.format(java.util.Locale.US,"%04d-%02d-%02d",y,m+1,d)
                dateLabel.text=eventDate
            },parts[0],parts[1]-1,parts[2]).apply{datePicker.maxDate=System.currentTimeMillis()}.show()
        }
        val notes=formInput(R.string.activity_notes,limit=1000,multiline=true)
        var saving=false
        button(R.string.farm_save){
            if(saving)return@button
            val value=try {
                FarmActivity(fieldId=field.id,kind=FarmRecordRules.kinds[kind.selectedItemPosition],
                    cropId=FarmRecordRules.crops[crop.selectedItemPosition],eventDate=FarmRecordRules.date(eventDate),
                    notes=FarmRecordRules.notes(notes.text.toString()))
            }catch(_:Exception){toast(R.string.farm_invalid);return@button}
            saving=true;val request=generation
            lifecycleScope.launch {
                try{db.farms().insertActivity(value);if(generation==request){toast(R.string.saved);fieldDetails(field.id)}}
                catch(e:kotlinx.coroutines.CancellationException){throw e}catch(_:Exception){saving=false;if(generation==request)toast(R.string.save_error)}
            }
        }
    }
    private fun language() {
        screen("language", R.string.language)
        val code=AppLanguage.current(this)
        card("English",getString(if(code=="en") R.string.language_selected else R.string.language_choose),R.drawable.ic_language) { chooseLanguage("en") }
        card(getString(R.string.language_shona),getString(if(code=="sn") R.string.language_selected else R.string.language_choose),R.drawable.ic_language) { chooseLanguage("sn") }
        text(getString(R.string.translation_warning))
        text(getString(R.string.ndebele_pending))
        text(getString(R.string.speech_notice),14)
    }
    private fun chooseCrop(doctor: Boolean) {
        screen("crops", R.string.crop)
        text(getString(if (doctor) R.string.select_doctor_crop else R.string.select_handbook_crop), 16)
        if(!doctor)button(R.string.pack_title){educationPacks()}
        crops.forEach { crop ->
            card(cropName(crop), getString(R.string.crop_entries, crop.problems.size), R.drawable.ic_leaf) {
                if (doctor) observe(crop) else handbook(crop)
            }
        }
    }
    private fun educationPacks() {
        screen("educationPacks",R.string.pack_title){chooseCrop(false)}
        text(getString(R.string.pack_notice))
        if(!EducationPacks.configured()){text(getString(R.string.pack_no_key),16,true);return}
        val request=generation
        lifecycleScope.launch{
            val p=withContext(Dispatchers.IO){EducationPacks.current(this@MainActivity)}
            if(generation!=request)return@launch
            text(if(p==null)getString(R.string.pack_none)else getString(R.string.pack_installed,p.version,p.entries.size),16,true)
            button(R.string.pack_import){packGeneration=generation;packPicker.launch(arrayOf("application/json","application/octet-stream","text/plain"))}
        }
    }
    private fun handbook(crop: Crop) {
        screen("handbook", R.string.handbook) { chooseCrop(false) }
        text(cropName(crop), 26, true)
        text(getString(R.string.draft_catalogue), 14)
        text(getString(R.string.field_notes_title), 19, true)
        card(getString(R.string.field_notes_title), getString(R.string.field_notes_description), R.drawable.ic_book) { lesson(crop) }
        text(getString(R.string.problem_index), 19, true)
        val search = EditText(this).apply {
            hint = getString(R.string.search_problems); minHeight = dp(52); setSingleLine(true)
            setPadding(dp(12), dp(8), dp(12), dp(8)); background = shape(white, 12, Color.rgb(218, 228, 218))
        }
        add(search)
        val results = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        add(results)
        fun render(query: String) {
            results.removeAllViews()
            val matches = crop.problems.filter { it.contains(query.trim(), ignoreCase = true) }
            if (matches.isEmpty()) results.addView(label(getString(R.string.no_matches)))
            matches.forEach { problem ->
                results.addView(Button(this).apply {
                    text = problem; isAllCaps = false; minHeight = dp(52); setTextColor(ink)
                    background = shape(white, 12, Color.rgb(218, 228, 218)); setPadding(dp(12), dp(12), dp(12), dp(12))
                    setOnClickListener { problemDetails(crop, problem) }
                }, LinearLayout.LayoutParams(-1, -2).apply { bottomMargin = dp(8) })
            }
        }
        search.addTextChangedListener(object : android.text.TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) { render(s?.toString().orEmpty()) }
            override fun afterTextChanged(s: android.text.Editable?) {}
        })
        render("")
        text(getString(R.string.no_treatments), 14)
    }
    private fun lesson(crop: Crop) {
        screen("lesson", R.string.field_notes_title) { handbook(crop) }
        text(cropName(crop), 24, true)
        listOf(R.string.note_1, R.string.note_2, R.string.note_3, R.string.note_4).forEachIndexed { i, id ->
            text(getString(R.string.numbered_step, i + 1, getString(id)), 17)
        }
        text(getString(R.string.field_notes_limit), 14)
        button(R.string.speech_guide) {
            speak(listOf(R.string.note_1,R.string.note_2,R.string.note_3,R.string.note_4,R.string.field_notes_limit).joinToString(". ") { getString(it) })
        }
        button(R.string.speech_stop) { speech.stop() }
        button(R.string.doctor) { observe(crop) }
    }
    private fun problemDetails(crop: Crop, problem: String) {
        screen("problem", R.string.problem_details) { handbook(crop) }
        text(cropName(crop), 14, true); text(problem, 25, true)
        text(getString(R.string.education_draft), 15, true)
        val entry=Handbook.find(this,crop.id,problem)
        if(entry==null) {
            text(getString(R.string.problem_pending),16)
            text(getString(R.string.review_pending),14)
        } else {
            val translated = if(AppLanguage.current(this)=="sn") HandbookShona.find(this,crop.id,problem) else null
            text(entry.kind,16,true)
            if(AppLanguage.current(this)=="sn") text(getString(R.string.translation_warning),14)
            text(getString(R.string.education_signs),18,true);text(translated?.signs ?: entry.signs)
            text(getString(R.string.education_observe),18,true);text(translated?.observation ?: entry.observation)
            if(AppLanguage.current(this)=="sn") text(getString(R.string.education_english),14,true)
            text(getString(R.string.spread_section),18,true);text(entry.explanation)
            text(getString(R.string.education_prevention),18,true);text(entry.prevention)
            text(getString(R.string.education_source),18,true);text(entry.sourceTitle,14)
            add(label(entry.sourceUrl,13,false,muted).apply { setTextIsSelectable(true) })
            text(getString(R.string.education_local_limit),14)
        }
        val extra=EducationPacks.problem(this,crop.id,problem)
        if(extra!=null){
            text(getString(R.string.pack_note_title),18,true)
            text(getString(R.string.pack_notice),14)
            text(extra.title,17,true);text(extra.body,16)
            text(getString(R.string.pack_revision,extra.revision),13)
            add(label(extra.source,13,false,muted).apply{setTextIsSelectable(true)})
        }
        text(getString(R.string.no_treatments), 15); text(getString(R.string.referral), 15)
        button(R.string.doctor) { observe(crop) }
    }
    private fun observe(crop: Crop) {
        screen("doctor", R.string.doctor) { chooseCrop(true) }
        text(cropName(crop), 22, true)
        text(getString(R.string.photo_step), 19, true)
        text(getString(R.string.tips))
        val image = ImageView(this).apply {
            contentDescription = getString(R.string.photo_description)
            background = shape(Color.rgb(227, 237, 225), 16)
            setImageResource(R.drawable.ic_leaf)
            setPadding(dp(12), dp(12), dp(12), dp(12))
            scaleType = ImageView.ScaleType.FIT_CENTER
            layoutParams = LinearLayout.LayoutParams(-1, dp(160))
        }
        panel.addView(image); preview = image
        button(R.string.camera) {
            try { photoGeneration = generation; camera.launch(null) } catch (_: ActivityNotFoundException) { toast(R.string.camera_error) }
            catch (_: SecurityException) { toast(R.string.camera_error) }
        }
        button(R.string.gallery) {
            try { photoGeneration = generation; gallery.launch("image/*") } catch (_: ActivityNotFoundException) { toast(R.string.photo_error) }
        }
        photoStatus = label(getString(R.string.photo_waiting), 15).also { add(it) }
        text(getString(R.string.model_unavailable), 15)
        text(getString(R.string.symptoms_step), 19, true)
        text(getString(R.string.questionnaire_intro))
        button(R.string.start_questions) { questionnaire(crop, Questionnaire.forCrop(crop.id), emptyList()) }
        text(getString(R.string.no_treatments))
        text(getString(R.string.referral))
    }
    private fun showPhoto(bitmap: Bitmap) {
        preview?.setImageBitmap(bitmap)
        // Sample at most 64 x 64 pixels; no full-resolution allocation.
        val quality = PhotoQuality.inspect(bitmap.width, bitmap.height) { x, y ->
            val pixel = bitmap.getPixel(x, y)
            (77 * Color.red(pixel) + 150 * Color.green(pixel) + 29 * Color.blue(pixel)) / 256
        }
        photoStatus?.text = getString(when (quality) {
            PhotoQuality.Result.TOO_SMALL -> R.string.quality_small
            PhotoQuality.Result.DARK -> R.string.quality_dark
            PhotoQuality.Result.BRIGHT -> R.string.quality_bright
            PhotoQuality.Result.LOW_DETAIL -> R.string.quality_detail
            PhotoQuality.Result.PREVIEW_ACCEPTED -> R.string.quality_ok
        })
    }
    private fun questionText(id: String): String = getString(when (id) {
        "leaf_marks" -> R.string.q_marks
        "yellowing" -> R.string.q_yellow
        "holes" -> R.string.q_holes
        "wilting" -> R.string.q_wilt
        "maize_stripes" -> R.string.q_maize_stripes
        "maize_whorl" -> R.string.q_maize_whorl
        "tomato_fruit" -> R.string.q_tomato_fruit
        "tomato_lower" -> R.string.q_tomato_lower
        "bean_pods" -> R.string.q_bean_pods
        "bean_pattern" -> R.string.q_bean_pattern
        else -> error("Unknown question")
    })
    private fun answerText(answer: Answer): String = getString(when (answer) {
        Answer.YES -> R.string.answer_yes
        Answer.NO -> R.string.answer_no
        Answer.UNSURE -> R.string.answer_unsure
    })
    private fun questionnaire(crop: Crop, questions: List<String>, answers: List<Answer>) {
        if (answers.size == questions.size) { reviewObservation(crop, questions, answers); return }
        screen("questionnaire", R.string.guided_questions) {
            if (answers.isEmpty()) observe(crop) else questionnaire(crop, questions, answers.dropLast(1))
        }
        text(cropName(crop), 20, true)
        text(getString(R.string.question_progress, answers.size + 1, questions.size), 14, true)
        add(ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
            max = questions.size; progress = answers.size; contentDescription = getString(R.string.question_progress, answers.size + 1, questions.size)
        })
        text(questionText(questions[answers.size]), 24, true)
        button(R.string.speech_listen) { speak(questionText(questions[answers.size])) }
        button(R.string.speech_stop) { speech.stop() }
        Answer.entries.forEach { answer -> button(answerText(answer)) { questionnaire(crop, questions, answers + answer) } }
        text(getString(R.string.questionnaire_intro), 14)
    }
    private fun reviewObservation(crop: Crop, questions: List<String>, answers: List<Answer>) {
        screen("review", R.string.review_observation) { questionnaire(crop, questions, answers.dropLast(1)) }
        text(cropName(crop), 24, true)
        text(getString(R.string.unconfirmed), 20, true)
        text(getString(R.string.model_unavailable))
        val entries = Questionnaire.summarize(questions, answers).map { (id, answer) ->
            getString(R.string.question_answer, questionText(id), answerText(answer))
        }
        entries.forEach { text(it, 15) }
        text(getString(R.string.link_field_optional),15,true)
        var linkedFieldId:String?=null
        val fieldLabel=label(getString(R.string.field_unlinked),14);add(fieldLabel)
        button(R.string.link_field_choose){
            val request=generation
            lifecycleScope.launch {
                val choices=try{db.farms().choices()}catch(e:kotlinx.coroutines.CancellationException){throw e}catch(_:Exception){if(generation==request)toast(R.string.history_error);return@launch}
                if(generation!=request)return@launch
                val names=listOf(getString(R.string.field_unlinked))+choices.map{"${it.farmName} / ${it.fieldName}"}
                AlertDialog.Builder(this@MainActivity).setTitle(R.string.link_field_choose)
                    .setItems(names.toTypedArray()){_,position->
                        linkedFieldId=choices.getOrNull(position-1)?.fieldId
                        fieldLabel.text=names[position]
                    }.setNegativeButton(R.string.cancel,null).show()
            }
        }
        var saving = false
        button(R.string.save) {
            if (!saving) {
                saving = true
                val request = generation
                lifecycleScope.launch {
                    try {
                        db.observations().insert(Observation(crop = crop.name, signs = entries.joinToString("\n"), fieldId=linkedFieldId))
                        if (generation == request) { toast(R.string.saved); history() }
                    } catch (_: Exception) { saving = false; toast(R.string.save_error) }
                }
            }
        }
        text(getString(R.string.no_treatments))
        text(getString(R.string.referral))
    }
    private fun history() {
        screen("history", R.string.history)
        text(getString(R.string.history_language_note),14)
        val request = generation
        lifecycleScope.launch {
            val entries = try { db.observations().recent() } catch (e:kotlinx.coroutines.CancellationException){throw e} catch (_: Exception) {
                if (generation == request) text(getString(R.string.history_error)); return@launch
            }
            if (generation != request) return@launch
            if (entries.isEmpty()) text(getString(R.string.no_history))
            val fieldNames=try{db.farms().choices().associateBy{it.fieldId}}catch(e:kotlinx.coroutines.CancellationException){throw e}catch(_:Exception){emptyMap()}
            if(generation!=request)return@launch
            entries.forEach {
                text(getString(R.string.history_entry, it.crop, DateFormat.getDateTimeInstance().format(Date(it.createdAt)),
                    it.signs.ifBlank { getString(R.string.no_signs) }, getString(R.string.unconfirmed)))
                it.fieldId?.let { id->fieldNames[id]?.let { f->text("${f.farmName} / ${f.fieldName}",13) } }
            }
            if (entries.isNotEmpty()) button(R.string.delete_history) {
                AlertDialog.Builder(this@MainActivity).setMessage(R.string.confirm_delete)
                    .setNegativeButton(R.string.cancel, null).setPositiveButton(R.string.delete) { _, _ ->
                        lifecycleScope.launch {
                            try { db.observations().clear(); history() } catch (_: Exception) { toast(R.string.save_error) }
                        }
                    }.show()
            }
        }
    }
    private fun decodeThumbnail(uri: Uri): Bitmap? = try {
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        contentResolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, bounds) }
        val sample=ThumbnailBudget.sample(bounds.outWidth,bounds.outHeight)
        if(sample==null)null else {
            contentResolver.openInputStream(uri)?.use {
                BitmapFactory.decodeStream(it,null,BitmapFactory.Options().apply {
                    inSampleSize=sample
                    inPreferredConfig=Bitmap.Config.ARGB_8888
                })
            }?.let { bitmap ->
                if(bitmap.width>640 || bitmap.height>640){
                    bitmap.recycle();null
                }else bitmap
            }
        }
    } catch (_: Exception) { null }
}
