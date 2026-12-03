package com.example.notenmanager

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.graphics.BitmapFactory
import android.os.Build
import android.os.Bundle
import android.view.MotionEvent
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import okhttp3.Request
import org.json.JSONObject
import kotlin.concurrent.thread

class MainActivity : AppCompatActivity() {

    private var current: JSONObject? = null
    private lateinit var bild: ImageView
    private lateinit var karte: FrameLayout
    private lateinit var korrektur: LinearLayout

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)
        Api.init(this)
        Scheduler.schedule(this)
        Berechtigungen.anfordern(this)

        bild = findViewById(R.id.bild)
        karte = findViewById(R.id.karte)
        korrektur = findViewById(R.id.korrektur)

        findViewById<EditText>(R.id.server).setText(Api.baseUrl)
        findViewById<Button>(R.id.btnServer).setOnClickListener {
            Api.serverSpeichern(this, findViewById<EditText>(R.id.server).text.toString())
            Toast.makeText(this, "Server gespeichert", Toast.LENGTH_SHORT).show()
        }
        findViewById<Button>(R.id.btnRechts).setOnClickListener { bestaetigen() }
        findViewById<Button>(R.id.btnLinks).setOnClickListener {
            korrektur.visibility = if (korrektur.visibility == View.VISIBLE) View.GONE else View.VISIBLE
        }
        findViewById<Button>(R.id.btnErneut).setOnClickListener { erneut() }
        findViewById<Button>(R.id.btnKorrigiert).setOnClickListener { korrigieren() }

        swipeErkennen()
        naechstenLaden()
    }

    private fun naechstenLaden() {
        thread {
            val d = Api.getJson("/api/naechster")
            runOnUiThread {
                if (d == null || d.optBoolean("leer")) {
                    current = null
                    findViewById<TextView>(R.id.leer).visibility = View.VISIBLE
                    karte.visibility = View.GONE
                    statusLaden()
                    return@runOnUiThread
                }
                current = d.getJSONObject("eintrag")
                val e = current!!
                findViewById<TextView>(R.id.leer).visibility = View.GONE
                karte.visibility = View.VISIBLE
                korrektur.visibility = View.GONE
                setText(R.id.fach, "Fach: ${e.optString("fach")}")
                setText(R.id.datum, "Datum: ${e.optString("datum").ifEmpty { "unbekannt" }}")
                setText(R.id.typ, "Typ: ${e.optString("typ")}")
                setText(R.id.titel, "Titel: ${e.optString("titel")}")
                setText(R.id.noten, "Noten: ${e.optJSONArray("noten")?.join(", ") ?: "–"}")
                findViewById<EditText>(R.id.kFach).setText(e.optString("fach"))
                findViewById<EditText>(R.id.kDatum).setText(e.optString("datum"))
                findViewById<EditText>(R.id.kTyp).setText(e.optString("typ"))
                findViewById<EditText>(R.id.kTitel).setText(e.optString("titel"))
                bildLaden(d.optString("bild_url"))
            }
        }
    }

    private fun bildLaden(pfad: String) {
        thread {
            try {
                val req = Request.Builder().url("${Api.baseUrl}$pfad").build()
                val bytes = ApiClientHolder.client.newCall(req).execute().use { it.body!!.bytes() }
                val bmp = BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
                runOnUiThread { if (bmp != null) bild.setImageBitmap(bmp) }
            } catch (_: Exception) { }
        }
    }

    private fun bestaetigen() {
        val e = current ?: return
        thread {
            Api.postJson("/api/bestaetigen", JSONObject().put("id", e.optString("id"))).use { }
            runOnUiThread { naechstenLaden() }
        }
    }

    private fun korrigieren() {
        val e = current ?: return
        thread {
            val body = JSONObject()
                .put("id", e.optString("id"))
                .put("fach", findViewById<EditText>(R.id.kFach).text.toString())
                .put("datum", findViewById<EditText>(R.id.kDatum).text.toString())
                .put("typ", findViewById<EditText>(R.id.kTyp).text.toString())
                .put("titel", findViewById<EditText>(R.id.kTitel).text.toString())
            Api.postJson("/api/korrigieren", body).use { }
            runOnUiThread { naechstenLaden() }
        }
    }

    private fun erneut() {
        val e = current ?: return
        thread {
            val r = Api.postJson("/api/erneut", JSONObject().put("id", e.optString("id")))
            val code = r.code
            r.close()
            runOnUiThread {
                if (code == 503) Toast.makeText(this, "Ollama ist gerade nicht erreichbar", Toast.LENGTH_LONG).show()
                naechstenLaden()
            }
        }
    }

    private fun statusLaden() {
        thread {
            val s = Api.getJson("/api/status")
            runOnUiThread {
                if (s != null) setText(R.id.status,
                    "${if (s.optBoolean("ollama_erreichbar")) "Ollama läuft" else "Ollama aus"} · offen: ${s.optInt("offen")} · wartend: ${s.optInt("wartend_im_eingang")}")
            }
        }
    }

    private fun swipeErkennen() {
        var startX = 0f
        karte.setOnTouchListener { _, event ->
            when (event.action) {
                MotionEvent.ACTION_DOWN -> { startX = event.x; true }
                MotionEvent.ACTION_UP -> {
                    val dx = event.x - startX
                    if (dx > 150) bestaetigen()
                    else if (dx < -150) findViewById<Button>(R.id.btnLinks).performClick()
                    true
                }
                else -> false
            }
        }
    }

    private fun setText(id: Int, text: String) {
        findViewById<TextView>(id).text = text
    }

    private object Berechtigungen {
        fun anfordern(activity: MainActivity) {
            val perm = if (Build.VERSION.SDK_INT >= 33) Manifest.permission.READ_MEDIA_IMAGES
                       else Manifest.permission.READ_EXTERNAL_STORAGE
            if (ContextCompat.checkSelfPermission(activity, perm) != PackageManager.PERMISSION_GRANTED) {
                ActivityCompat.requestPermissions(activity, arrayOf(perm), 1)
            }
        }
    }

    private object ApiClientHolder {
        val client = okhttp3.OkHttpClient()
    }
}
