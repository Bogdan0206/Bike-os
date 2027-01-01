package com.bogdan0206.bikeosconnect

import android.app.Notification
import android.content.ComponentName
import android.content.Context
import android.media.AudioManager
import android.media.MediaMetadata
import android.media.session.MediaSessionManager
import android.media.session.PlaybackState
import android.os.SystemClock
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import com.facebook.react.ReactPackage
import com.facebook.react.bridge.*
import com.facebook.react.uimanager.ViewManager

class BikeListener : NotificationListenerService() {
    companion object {
        @Volatile var activeUntil=0L
        @Volatile var category=0
        @Volatile var until=0L
    }
    override fun onNotificationPosted(sbn: StatusBarNotification) {
        val now=SystemClock.elapsedRealtime()
        if (now>=activeUntil) return
        val kind=when(sbn.notification.category) {
            Notification.CATEGORY_CALL -> 1
            Notification.CATEGORY_MESSAGE -> 2
            else -> return
        }
        category=kind
        until=now+6000L
    }
}

class BikeAudio(private val ctx:ReactApplicationContext): ReactContextBaseJavaModule(ctx) {
    override fun getName()="BikeAudio"
    private fun controller()=(ctx.getSystemService(Context.MEDIA_SESSION_SERVICE) as MediaSessionManager)
        .getActiveSessions(ComponentName(ctx,BikeListener::class.java)).let { list ->
            list.firstOrNull { it.playbackState?.state==PlaybackState.STATE_PLAYING } ?: list.firstOrNull()
        }
    @ReactMethod fun read(p:Promise) {
        try {
            val c=controller()
            val m=c?.metadata
            val now=SystemClock.elapsedRealtime()
            BikeListener.activeUntil=now+3000L
            val result=Arguments.createArray()
            result.pushInt(if (now<BikeListener.until) BikeListener.category else 0)
            result.pushString(m?.getString(MediaMetadata.METADATA_KEY_TITLE).orEmpty())
            result.pushString(m?.getString(MediaMetadata.METADATA_KEY_ARTIST).orEmpty())
            result.pushInt(if(c?.playbackState?.state==PlaybackState.STATE_PLAYING) 1 else 0)
            result.pushInt(((c?.playbackState?.position ?: 0L)/1000).toInt())
            result.pushInt(((m?.getLong(MediaMetadata.METADATA_KEY_DURATION) ?: 0L)/1000).toInt())
            p.resolve(result)
        } catch(e:Exception){ p.reject("access",e) }
    }
    @ReactMethod fun control(key:Int){
        if(SystemClock.elapsedRealtime()>=BikeListener.activeUntil)return
        try{
            val c=controller()?:return
            val t=c.transportControls
            when(key){
                2 -> if(c.playbackState?.state==PlaybackState.STATE_PLAYING)t.pause() else t.play()
                3 -> t.skipToNext()
                4 -> t.skipToPrevious()
                5,6 -> c.adjustVolume(if(key==5)AudioManager.ADJUST_RAISE else AudioManager.ADJUST_LOWER,0)
            }
        }catch(_:Exception){}
    }
}
class BikePackage : ReactPackage {
    override fun createNativeModules(c:ReactApplicationContext):List<NativeModule> = listOf(BikeAudio(c))
    override fun createViewManagers(c:ReactApplicationContext):List<ViewManager<*,*>> = emptyList()
}
