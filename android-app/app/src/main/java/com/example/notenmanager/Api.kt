package com.example.notenmanager

import android.content.Context
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.Response
import okio.BufferedSink
import org.json.JSONObject
import java.io.InputStream

object Api {
    private val client = OkHttpClient()
    lateinit var baseUrl: String

    fun init(context: Context) {
        val prefs = context.getSharedPreferences("settings", Context.MODE_PRIVATE)
        baseUrl = (prefs.getString("server", "http://192.168.1.20:6534") ?: "").removeSuffix("/")
    }

    fun serverSpeichern(context: Context, url: String) {
        context.getSharedPreferences("settings", Context.MODE_PRIVATE)
            .edit().putString("server", url.removeSuffix("/")).apply()
        baseUrl = url.removeSuffix("/")
    }

    fun getJson(path: String): JSONObject? {
        val req = Request.Builder().url("$baseUrl$path").build()
        client.newCall(req).execute().use { r ->
            if (!r.isSuccessful) return null
            return JSONObject(r.body!!.string())
        }
    }

    fun postJson(path: String, body: JSONObject): Response {
        val rb = body.toString().toRequestBody("application/json".toMediaType())
        val req = Request.Builder().url("$baseUrl$path").post(rb).build()
        return client.newCall(req).execute()
    }

    fun uploadStream(dateiname: String, mime: String, input: InputStream): Boolean {
        val body = object : RequestBody() {
            override fun contentType() = mime.toMediaType()
            override fun writeTo(sink: BufferedSink) {
                input.use { it.copyTo(sink.outputStream()) }
            }
        }
        val mp = MultipartBody.Builder().setType(MultipartBody.FORM)
            .addFormDataPart("foto", dateiname, body)
            .build()
        val req = Request.Builder().url("$baseUrl/api/upload").post(mp).build()
        client.newCall(req).execute().use { return it.isSuccessful }
    }
}
