const fs=require('fs'), path=require('path')
const {withAndroidManifest,withMainApplication,withDangerousMod}=require('expo/config-plugins')
module.exports=config=>{
 config=withAndroidManifest(config,c=>{
  const app=c.modResults.manifest.application[0]
  app.service=app.service||[]
  if(!app.service.some(x=>x.$['android:name']==='.BikeListener'))app.service.push({
    $:{'android:name':'.BikeListener','android:exported':'false','android:permission':'android.permission.BIND_NOTIFICATION_LISTENER_SERVICE'},
    'intent-filter':[{action:[{$:{'android:name':'android.service.notification.NotificationListenerService'}}]}]
  })
  return c
 })
 config=withMainApplication(config,c=>{
  const needle='PackageList(this).packages.apply {'
  if(!c.modResults.contents.includes(needle))throw Error('Missing package list')
  if(!c.modResults.contents.includes('add(BikePackage())'))c.modResults.contents=c.modResults.contents.replace(needle,needle+'\n              add(BikePackage())')
  return c
 })
 return withDangerousMod(config,['android',async c=>{
  const dest=path.join(c.modRequest.platformProjectRoot,'app/src/main/java/com/bogdan0206/bikeosconnect')
  fs.mkdirSync(dest,{recursive:true})
  fs.copyFileSync(path.join(__dirname,'BikePackage.kt'),path.join(dest,'BikePackage.kt'))
  return c
 }])
}
