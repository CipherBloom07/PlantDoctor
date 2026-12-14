package zw.farmhandy.plantdoctor

import android.app.AlertDialog
import android.content.ActivityNotFoundException
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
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
import java.text.DateFormat
import java.util.Date

class MainActivity : ComponentActivity() {
    private lateinit var panel: LinearLayout
    private lateinit var db: FarmDatabase
    private lateinit var crops: List<Crop>
    private var preview: ImageView? = null
    private var currentScreen = "home"
    private val camera = registerForActivityResult(ActivityResultContracts.TakePicturePreview()) { bitmap ->
        if (bitmap != null && currentScreen == "doctor") preview?.setImageBitmap(bitmap)
    }
    private val gallery = registerForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) lifecycleScope.launch {
            val bitmap = withContext(Dispatchers.IO) { decodeThumbnail(uri) }
            if (currentScreen == "doctor") {
                if (bitmap == null) toast(R.string.photo_error) else preview?.setImageBitmap(bitmap)
            }
        }
    }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        db = Room.databaseBuilder(applicationContext, FarmDatabase::class.java, "farmhandy.db").build()
        crops = Catalogue.read(this)
        window.statusBarColor = Color.rgb(23, 66, 45)
        window.navigationBarColor = Color.rgb(23, 66, 45)
        home()
    }
    private fun dp(n: Int) = (n * resources.displayMetrics.density).toInt()
    private fun toast(id: Int) = Toast.makeText(this, id, Toast.LENGTH_SHORT).show()
    private fun screen(key: String, title: Int) {
        currentScreen = key
        preview = null
        panel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(24), dp(20), dp(24))
            setBackgroundColor(Color.rgb(245, 248, 242))
        }
        val scroll = ScrollView(this).apply { addView(panel); isFillViewport = true }
        setContentView(scroll)
        text(getString(title), 28, true)
        text(getString(R.string.prototype), 13)
        if (key != "home") button(R.string.back) { home() }
    }
    private fun text(value: String, size: Int = 16, bold: Boolean = false) {
        panel.addView(TextView(this).apply {
            text = value; textSize = size.toFloat()
            setTextColor(Color.rgb(27, 54, 37))
            if (bold) setTypeface(typeface, android.graphics.Typeface.BOLD)
            setPadding(0, dp(8), 0, dp(8))
        })
    }
    private fun button(label: Int, action: () -> Unit) = button(getString(label), action)
    private fun button(label: String, action: () -> Unit) {
        panel.addView(Button(this).apply {
            text = label; isAllCaps = false; minHeight = dp(56)
            setOnClickListener { action() }
        })
    }
    private fun home() {
        screen("home", R.string.app_name)
        text(getString(R.string.subtitle), 20)
        button(R.string.doctor) { chooseCrop(true) }
        button(R.string.handbook) { chooseCrop(false) }
        button(R.string.history) { history() }
        button(R.string.language) {
            screen("language", R.string.language)
            button(R.string.english) { home() }
            text(getString(R.string.shona_pending))
            text(getString(R.string.ndebele_pending))
        }
        text(getString(R.string.data_local))
    }
    private fun chooseCrop(doctor: Boolean) {
        screen("crops", R.string.crop)
        crops.forEach { crop -> button(crop.name) { if (doctor) observe(crop) else handbook(crop) } }
    }
    private fun handbook(crop: Crop) {
        screen("handbook", R.string.handbook)
        text(crop.name, 22, true)
        text(getString(R.string.draft_catalogue))
        crop.problems.forEach { text(it) }
        text(getString(R.string.no_treatments))
        text(getString(R.string.referral))
    }
    private fun observe(crop: Crop) {
        screen("doctor", R.string.doctor)
        text(crop.name, 22, true)
        text(getString(R.string.tips))
        val image = ImageView(this).apply {
            contentDescription = getString(R.string.photo_description)
            scaleType = ImageView.ScaleType.FIT_CENTER
            layoutParams = LinearLayout.LayoutParams(-1, dp(160))
        }
        panel.addView(image); preview = image
        button(R.string.camera) {
            try { camera.launch(null) } catch (_: ActivityNotFoundException) { toast(R.string.camera_error) }
            catch (_: SecurityException) { toast(R.string.camera_error) }
        }
        button(R.string.gallery) {
            try { gallery.launch("image/*") } catch (_: ActivityNotFoundException) { toast(R.string.photo_error) }
        }
        text(getString(R.string.model_unavailable))
        text(getString(R.string.symptoms), 20, true)
        val signs = listOf(R.string.spots, R.string.yellow, R.string.holes, R.string.wilt).map { id ->
            CheckBox(this).apply { text = getString(id); minHeight = dp(48); panel.addView(this) }
        }
        button(R.string.save) {
            val selected = signs.filter { it.isChecked }.joinToString(getString(R.string.separator)) { it.text.toString() }
            lifecycleScope.launch {
                try {
                    db.observations().insert(Observation(crop = crop.name, signs = selected))
                    toast(R.string.saved); history()
                } catch (_: Exception) { toast(R.string.save_error) }
            }
        }
        text(getString(R.string.no_treatments))
        text(getString(R.string.referral))
    }
    private fun history() {
        screen("history", R.string.history)
        lifecycleScope.launch {
            val entries = try { db.observations().recent() } catch (_: Exception) {
                if (currentScreen == "history") text(getString(R.string.history_error)); return@launch
            }
            if (currentScreen != "history") return@launch
            if (entries.isEmpty()) text(getString(R.string.no_history))
            entries.forEach {
                text(getString(R.string.history_entry, it.crop, DateFormat.getDateTimeInstance().format(Date(it.createdAt)),
                    it.signs.ifBlank { getString(R.string.no_signs) }, getString(R.string.unconfirmed)))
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
        if (bounds.outWidth <= 0 || bounds.outHeight <= 0) null else {
            var sample = 1
            while (maxOf(bounds.outWidth, bounds.outHeight) / sample > 640) sample *= 2
            contentResolver.openInputStream(uri)?.use {
                BitmapFactory.decodeStream(it, null, BitmapFactory.Options().apply { inSampleSize = sample })
            }
        }
    } catch (_: Exception) { null }
}
