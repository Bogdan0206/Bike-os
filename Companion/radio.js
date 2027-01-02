import {PermissionsAndroid as P,Platform,NativeModules,AppState} from 'react-native'
import {BleManager} from 'react-native-ble-plx'
import * as Battery from 'expo-battery'
import {uid,exchange} from './wire'
import {valid} from './bike'
let shareMedia=false,lastCommand=null
export function androidMedia(enable){shareMedia=enable;lastCommand=null}
const encodeLabel=s=>Array.from(s).slice(0,16).map(ch=>ch.codePointAt(0)>65535?' ':ch).map(ch=>encodeURIComponent(ch).replace(/%/g,'').replace(/^.$/,()=>ch.charCodeAt(0).toString(16).padStart(2,'0'))).join('')
async function androidInfo(){
 if(!shareMedia||AppState.currentState!=='active')return []
 try{
  const [type,title,artist,playing,elapsed,length]=await NativeModules.BikeAudio.read()
  return [type,encodeLabel(title),encodeLabel(artist),playing,elapsed,length]
 }catch{return []}
}
let ble,device,seq=0,power=-1,updated=0,session=0
const delay=ms=>new Promise(r=>setTimeout(r,ms))
async function open(){
 if(Platform.OS==='android'){
  const list=Platform.Version>=31?[P.PERMISSIONS.BLUETOOTH_SCAN,P.PERMISSIONS.BLUETOOTH_CONNECT]:[P.PERMISSIONS.ACCESS_FINE_LOCATION]
  const granted=await P.requestMultiple(list)
  if(list.some(k=>granted[k]!==P.RESULTS.GRANTED))throw Error('Разреши поиск Bluetooth-устройств')
 }
 if(!ble)ble=new BleManager()
 for(let i=0;i<30&&(await ble.state())!=='PoweredOn';i++)await delay(250)
 if(await ble.state()!=='PoweredOn')throw Error('Включи Bluetooth')
 const found=await new Promise((resolve,reject)=>{
  const timer=setTimeout(()=>reject(Error('BikeOS не найден. Удерживай B в меню «Приложение».')),12000)
  ble.startDeviceScan([uid(0)],null,(error,d)=>{
   if(!error&&!d)return
   clearTimeout(timer)
   if(error)reject(error)
   else resolve(d)
  }).catch(e=>{clearTimeout(timer);reject(e)})
 }).finally(()=>ble.stopDeviceScan())
 device=await found.connect({timeout:15000,requestMTU:185})
 await device.discoverAllServicesAndCharacteristics()
 // Reading the protected characteristic triggers the OS pairing dialog.
 for(let i=0;i<25;i++){
  try{await device.readCharacteristicForService(uid(0),uid(2));return}
  catch(e){if(i===24||!await device.isConnected())throw e;await delay(600)}
 }
}
export function closeBLE(){
 androidMedia(false)
 session++
 const old=device
 device=null
 old?.cancelConnection().catch(()=>{})
}
export async function bluetooth(pin,cmd,value,tracking){
 if(!/^\d{6}$/.test(pin))throw Error('Введи 6 цифр PIN')
 const current=session
 if(!device)await open()
 else if(!await device.isConnected()){
  if(cmd)throw Error('Bluetooth отключён')
  const previous=device.id
  device=await ble.connectToDevice(previous,{timeout:8000,requestMTU:185})
  await device.discoverAllServicesAndCharacteristics()
  lastCommand=null
 }
 if(current!==session)throw Error('Соединение закрыто')
 if(Date.now()-updated>30000){
  const n=await Battery.getBatteryLevelAsync().catch(()=>-1)
  power=n>=0&&n<=1?Math.round(n*100):-1
  updated=Date.now()
 }
 const audio=await androidInfo()
 const payload=[pin,cmd,value,power,Date.now()%86400000,Number(tracking),audio]
 if(JSON.stringify(payload).length>480)payload[6]=[]
 seq=seq%255+1
 let timeout
 try{
  const s=await Promise.race([exchange(device,seq,payload),
   new Promise((_,reject)=>{timeout=setTimeout(()=>reject(Error('Тайм-аут Bluetooth')),6000)})])
  if(!['5.0.0','5.1.0'].includes(s.version)||!valid(s))throw Error('Нужна BikeOS 5.0.0 или 5.1.0')
  if(shareMedia&&audio.length&&s.audio&&AppState.currentState==='active'){
   const [id,key]=s.audio
   if(lastCommand!==null&&lastCommand!==id&&key)NativeModules.BikeAudio.control(key)
   lastCommand=id
  }
  return s
 }finally{clearTimeout(timeout)}
}
