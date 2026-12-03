package com.example.notenmanager

import android.content.ContentUris
import android.content.Context
import android.provider.MediaStore
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

class SyncWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result {
        Api.init(applicationContext)
        val prefs = applicationContext.getSharedPreferences("sync", Context.MODE_PRIVATE)
        val einTagMs = 24L * 3600 * 1000
        var newest = prefs.getLong("lastSync", System.currentTimeMillis() - einTagMs)

        val cr = applicationContext.contentResolver
        val projection = arrayOf(
            MediaStore.Images.Media._ID,
            MediaStore.Images.Media.DISPLAY_NAME,
            MediaStore.Images.Media.DATE_TAKEN,
            MediaStore.Images.Media.MIME_TYPE
        )
        val selection = "${MediaStore.Images.Media.DATE_TAKEN} > ?"
        val args = arrayOf(newest.toString())
        val sort = "${MediaStore.Images.Media.DATE_TAKEN} ASC"

        cr.query(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, projection, selection, args, sort)
            ?.use { cursor ->
                while (cursor.moveToNext()) {
                    val id = cursor.getLong(0)
                    val name = cursor.getString(1) ?: "foto.jpg"
                    val taken = cursor.getLong(2)
                    val mime = cursor.getString(3) ?: "image/jpeg"
                    val uri = ContentUris.withAppendedId(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, id)
                    val ok = cr.openInputStream(uri)?.use { input ->
                        Api.uploadStream(name, mime, input)
                    } == true
                    if (ok && taken > newest) newest = taken
                }
            }

        prefs.edit().putLong("lastSync", newest).apply()
        return Result.success()
    }
}
