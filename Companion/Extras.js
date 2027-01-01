import React,{useEffect,useState,useRef} from 'react'
import {View,TextInput,Alert,Share,Image,Platform,AppState} from 'react-native'
import {CameraView,useCameraPermissions} from 'expo-camera'
import * as Location from 'expo-location'
import {androidMedia} from './radio'
import {Linking} from 'react-native'
import {points} from './wire'
function RemoteCamera({token,Btn,T}){
 const [permission,ask]=useCameraPermissions()
 const [open,setOpen]=useState(false),[photo,setPhoto]=useState(null)
 const camera=useRef(null),ready=useRef(false),busy=useRef(false),last=useRef(token)
 async function capture(){
  if(busy.current||!ready.current||!camera.current||AppState.currentState!=='active')return
  busy.current=true
  try{
   const image=await camera.current.takePictureAsync({quality:.85})
   if(image)setPhoto(image.uri)
  }catch{Alert.alert('Не удалось сделать снимок')}
  finally{busy.current=false}
 }
 useEffect(()=>{
  if(last.current!==token&&open)capture()
  last.current=token
 },[token,open])
 useEffect(()=>{
  const listener=AppState.addEventListener('change',s=>{if(s!=='active'){ready.current=false;setOpen(false)}})
  return ()=>listener.remove()
 },[])
 return <>
 <T>AtomS3 → Remote → Shutter. Снимок делается только при открытом видоискателе.</T>
 {open&&<CameraView ref={camera} style={{height:260}} onCameraReady={()=>{ready.current=true}}/>}
 <Btn title={open?'Закрыть камеру':'Открыть камеру'} on={async()=>{
  if(open){ready.current=false;setOpen(false);return}
  if(permission?.granted||(await ask()).granted)setOpen(true)
  else Alert.alert('Разреши доступ к камере')
 }}/>
 {open&&<Btn title="Снять" on={capture}/>}
 {photo&&<><Image source={{uri:photo}} style={{height:140}} resizeMode="contain"/>
 <Btn title="Поделиться снимком" on={async()=>{try{await require('expo-sharing').shareAsync(photo)}catch{Alert.alert('Не удалось открыть отправку')}}}/></>}
 </>
}
export default function Extras({d,send,Card,Btn,T,Row,s,record,toggle,trail}){
 const [sharing,setSharing]=useState(false)
 useEffect(()=>()=>androidMedia(false),[])
 const [route,setRoute]=useState(''),[forecast,setForecast]=useState('')
 async function weather(){
  try{
   if(!(await Location.requestForegroundPermissionsAsync()).granted)throw Error()
   setForecast('Запрос погоды…')
   const {coords}=await Location.getCurrentPositionAsync({accuracy:Location.Accuracy.Balanced})
   const r=await fetch('https://api.open-meteo.com/v1/forecast?latitude='+coords.latitude.toFixed(1)+'&longitude='+coords.longitude.toFixed(1)+'&current=temperature_2m,wind_speed_10m&hourly=precipitation_probability&forecast_hours=1')
   const w=await r.json()
   const data=[w.current.temperature_2m,w.current.wind_speed_10m,w.hourly.precipitation_probability[0]]
   if(!data.every(Number.isFinite))throw Error()
   const [a,b,c]=data.map(Math.round)
   setForecast(a+' °C · ветер '+b+' км/ч · осадки '+c+'%')
   await send('weather',[a,b,c])
  }catch{setForecast('Нет прогноза. Проверь геолокацию и интернет.')}
 }
 return <>
 <Card><T b size={20}>Bluetooth · T-Display</T>
 <T>Питание {d.boardMV?(d.boardMV/1000).toFixed(2)+' В':'—'} · память {Math.round(d.ram/1024)} КБ</T>
 <T>AtomS3 · {d.motion}</T>
 {d.motionAxes&&<T>Ускорение {d.motionAxes.slice(0,3).map(n=>n.toFixed(2)).join(' / ')} g</T>}
 <T>Экспериментальные сигналы удара и движения. Пульт нужно закрепить на велосипеде.</T>
 <Btn title={d.guard?'Снять с охраны':'Контроль движения'} disabled={!d.guard&&!d.motionAxes} on={()=>send('guard',+!d.guard)}/>
 <Btn title="Экран Connect" on={()=>send('page',20)}/>
 </Card>
 <Card><T b size={20}>Погода · Open-Meteo</T><T>При запросе координаты округляются до 0,1° и отправляются в Open-Meteo.</T>
 {!!forecast&&<T>{forecast}</T>}<Btn title="Запросить и передать" on={weather}/></Card>
 <Card><T b size={20}>Навигация по точкам</T><T>До 12 строк в формате «широта, долгота». Стрелка ведёт по прямой, точка сменится в радиусе 18 м.</T>
 <TextInput multiline style={s.input} value={route} onChangeText={setRoute} placeholder="55.12345, 92.12345" placeholderTextColor="#a3afae"/>
 <Row><Btn title="На руль" on={()=>{try{send('track',points(route))}catch(e){Alert.alert(e.message)}}}/><Btn title="Очистить" on={()=>send('track',[])}/></Row>
 <T>Трек в памяти телефона · {trail.current.length} точек</T>
 <Btn title={record?'Остановить запись':'Записывать координаты с платы'} on={toggle}/>
 <Btn title="Поделиться треком CSV" disabled={!trail.current.length} on={()=>Share.share({message:'utc,lat,lon\n'+trail.current.map(a=>a.join(',')).join('\n')}).catch(()=>Alert.alert('Ошибка отправки'))}/>
 <Btn title="Удалить трек" on={()=>Alert.alert('Удалить координаты?','',[{text:'Отмена'},{text:'Удалить',onPress:()=>{trail.current=[]}}])}/>
 </Card>
 {Platform.OS==='android'&&<Card><T b size={20}>Музыка и уведомления</T>
 <T>Доступ Android к уведомлениям нужен для управления плеером. На руль отправляются трек, исполнитель и тип события (звонок или сообщение), без текста переписки. Только пока открыт пульт.</T>
 <Btn title="Настройки доступа Android" on={()=>Linking.sendIntent('android.settings.ACTION_NOTIFICATION_LISTENER_SETTINGS').catch(()=>Alert.alert('Открой доступ к уведомлениям в настройках'))}/>
 <Btn active={sharing} title={sharing?'Остановить передачу':'Включить передачу'} on={()=>{androidMedia(!sharing);setSharing(!sharing)}}/>
 {sharing&&<T>{d.music[0]==='ANDROID'?d.music[1]||'Плеер не активен':'Проверь доступ к уведомлениям'}</T>}
 </Card>}
 {Platform.OS==='ios'&&<Card><T b size={20}>Музыка · Apple Media Service</T>
 <T>{d.music[0]} · {d.music[1]} {d.music[2]}</T>
 <T>{d.music[3]} / {d.music[4]} с</T>
 {d.music[0]==='CONNECT'?<Btn title="Подключить музыку" on={()=>send('ams',1)}/>:d.music[0]==='READY'&&<>
 <Row>{['Назад','Пауза / пуск','Далее'].map((v,i)=><Btn key={i} title={v} on={()=>send('media',[4,2,3][i])}/>)}</Row>
 <Row><Btn title="Тише" on={()=>send('media',6)}/><Btn title="Громче" on={()=>send('media',5)}/></Row></>}
 </Card>}
 <Card><T b size={20}>Камера</T><RemoteCamera token={d.camera} Btn={Btn} T={T}/></Card>
 </>
}
