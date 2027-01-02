import {bluetooth,closeBLE} from './radio'
import {Vibration} from 'react-native'
import Extras from './Extras'
import {useKeepAwake} from 'expo-keep-awake'
function Awake(){useKeepAwake();return null}
import usePhoneGPS from './PhoneGPS'
import React,{useEffect,useRef,useState} from 'react'
import {View,Text,Pressable,TextInput,ScrollView,StatusBar,StyleSheet,Alert,AppState,KeyboardAvoidingView,Platform,Share} from 'react-native'
import {SafeAreaProvider,SafeAreaView} from 'react-native-safe-area-context'
import {Ionicons as Icon} from '@expo/vector-icons'
import Storage from '@react-native-async-storage/async-storage'
import Svg,{Path,Circle,Rect} from 'react-native-svg'
import {pages,rank,ranks,levels,clock,request} from './bike'
const lime='#beff60',ink='#101516',muted='#a3afae',white='#f6faf8'
const tabs=[['speedometer-outline','Поездка'],['flag-outline','Цели'],['grid-outline','Пульт'],['albums-outline','Журнал'],['options-outline','Связь']]
const configs=[['Язык','Русский','English'],['Часовой пояс','Москва','Красноярск'],['Акцент','Мята','Синий','Янтарь','Красный','Лиловый','Белый','Бирюза','По скорости'],['Яркость','25%','60%','100%'],['Тема','Тёмная','Светлая'],['Заставка','Выкл','Вкл']]
const key='rides-v1'
function T({children,size=16,c=white,b=false,style}){return <Text style={[{fontSize:size,color:c,fontWeight:b?'700':'400',fontVariant:['tabular-nums']},style]}>{children}</Text>}
function Card({children}){return <View style={s.card}>{children}</View>}
function Row({children}){return <View style={s.row}>{children}</View>}
function Btn({title,on,active=false,disabled=false}){return <Pressable accessibilityRole="button" disabled={disabled} onPress={on} style={({pressed})=>[s.btn,active&&{backgroundColor:lime},(pressed||disabled)&&{opacity:.5}]}><T size={14} b c={active?ink:white}>{title}</T></Pressable>}
function Bar({n}){return <View style={s.bar}><View style={{width:Math.max(0,Math.min(100,n*100))+'%',height:7,backgroundColor:lime,borderRadius:6}}/></View>}
function Metric({title,value}){return <View style={{flex:1,gap:5}}><T c={muted} size={13}>{title}</T><T b size={21}>{value}</T></View>}
function Gauge({speed}){
 const a=Math.min(1,(speed||0)/50)*Math.PI
 return <View style={{height:188,alignItems:'center',justifyContent:'flex-end',paddingBottom:12}}>
 <Svg width="100%" height="100%" viewBox="0 0 310 188" style={StyleSheet.absoluteFill}>
 <Path d="M 19 155 A 136 136 0 0 1 291 155" fill="none" stroke="#354242" strokeWidth={12} strokeLinecap="round"/>
 {!!speed&&<Path d={'M 19 155 A 136 136 0 0 1 '+(155-136*Math.cos(a))+' '+(155-136*Math.sin(a))} stroke={lime} strokeWidth={12} fill="none" strokeLinecap="round"/>}
 {Array.from({length:31},(_,i)=><Circle key={i} cx={155-117*Math.cos(i*Math.PI/30)} cy={155-117*Math.sin(i*Math.PI/30)} r={i%5?1:2.5} fill={muted}/>)}
 </Svg><T b size={62}>{speed==null?'—':speed.toFixed(1)}</T><T c={lime} b>км/ч</T></View>
}
function Cat(){return <Svg width={58} height={52} viewBox="0 0 9 8">{['100000001','110000011','111111111','111111111','101111101','111101111','111010111','011111110'].map((l,y)=>l.split('').map((b,x)=>b==='1'?<Rect key={y+'-'+x} x={x} y={y} width={1} height={1} fill={lime}/>:null))}</Svg>}
function Goal({i,d,send}){
 const [edit,set]=useState(null),goal=d.targets[i],done=d.progress[i]/1e6
 return <Card><Row><T b size={20}>{['Сегодня','Неделя','Месяц'][i]}</T><T c={lime}>{goal&&d.dated?Math.floor(100*done/goal)+'%':'—'}</T></Row>
 <T>{d.dated?done.toFixed(2):'—'} / {goal||'выкл'} км</T><Bar n={goal&&d.dated?done/goal:0}/>
 <Row><TextInput style={[s.input,{flex:1}]} value={edit??String(goal)} keyboardType="number-pad" maxLength={4} onChangeText={x=>set(x.replace(/[^0-9]/g,''))}/><Btn title="Записать" disabled={!edit} on={async()=>{if(await send('target'+i,+edit))set(null)}}/></Row></Card>
}
function Screens({d,send,busy,back}){
 const count=d.version.startsWith('5.')?22:20
 const supported=Number.isInteger(d.screenMask)
 const all=(1<<count)-1
 const [draft,setDraft]=useState(null)
 const mask=draft?.mask??d.screenMask??all,first=draft?.first??d.cfg[6]
 const selected=pages.slice(0,count).filter((_,i)=>mask&(1<<i)).length
 function toggle(i){
  const next=mask^(1<<i)
  if(!next)return
  let start=first
  while(!(next&(1<<start)))start=(start+1)%count
  setDraft({mask:next,first:start})
 }
 async function apply(){
  if(await send('screens',mask*32+first))setDraft(null)
 }
 return <>
 <Row><Btn title="‹ Назад" on={back}/><T b size={25}>Экраны</T><T c={lime}>{selected}/{count}</T></Row>
 <T c={muted}>{supported?'Отметь экраны для кнопок T-Display и AtomS3. Звезда задаёт экран при запуске.':'Для выбора набора обнови T-Display до 5.1.0. Сейчас можно открыть экран или назначить его стартовым.'}</T>
 {supported&&<Row><Btn title="Все" on={()=>setDraft({mask:all,first})}/><Btn title="Только стартовый" on={()=>setDraft({mask:1<<first,first})}/></Row>}
 {supported&&<Btn title={draft?'Сохранить на плате':'Настройки сохранены'} disabled={!draft||busy} active={!!draft} on={apply}/>}
 <Card>{pages.slice(0,count).map((name,i)=>{
  const checked=!!(mask&(1<<i))
  return <View key={name} style={{gap:6,borderBottomWidth:1,borderColor:'#394747',paddingBottom:10}}>
   <Row>
    <Pressable accessibilityRole={supported?'checkbox':'button'} accessibilityState={{checked}} disabled={busy} style={{flex:1,minHeight:46,justifyContent:'center'}} onPress={()=>supported?toggle(i):send('page',i)}>
     <T b c={checked?white:muted}>{supported?(checked?'☑  ':'☐  '):''}{i+1} · {name}</T>
     {first===i&&<T size={12} c={lime}>Стартовый</T>}
    </Pressable>
    <Pressable accessibilityRole="button" accessibilityLabel={'При запуске: '+name} accessibilityState={{selected:first===i}} disabled={busy} style={{padding:11}} onPress={()=>supported?setDraft({mask:mask|(1<<i),first:i}):send('cfg6',i)}>
     <Icon name={first===i?'star':'star-outline'} size={23} color={first===i?lime:muted}/>
    </Pressable>
   </Row>
   <Btn title={d.page===i?'На руле':'Показать на руле'} disabled={busy||d.page===i} on={()=>send('page',i)}/>
  </View>
 })}</Card>
 {supported&&<Btn title="Сохранить на плате" active disabled={!draft||busy} on={apply}/>}
 <Btn title="Назад к настройкам" on={back}/>
 </>
}
function Main(){
 const [tab,go]=useState(4),[host,H]=useState('192.168.4.1'),[pin,P]=useState(''),[d,D]=useState(null),[err,E]=useState(''),[busy,B]=useState(false),[rides,R]=useState([]),[loaded,L]=useState(false),[msg,M]=useState('')
 const phone=usePhoneGPS()
 const [ble,setBLE]=useState(true),[record,setRecord]=useState(false)
 const trail=useRef([]),tracking=useRef(false),seen=useRef('')
 function toggle(){tracking.current=!tracking.current;setRecord(tracking.current)}
 function release(){closeBLE();tracking.current=false;setRecord(false);seen.current=''}
 useEffect(()=>()=>closeBLE(),[])
 const lock=useRef(false),epoch=useRef(0),scroll=useRef(null)
 function jump(i){go(i);scroll.current?.scrollTo({y:0,animated:false});M('')}
 function disconnect(){release();phone.stop();epoch.current++;D(null);P('');M('');E('');jump(4)}
 async function send(cmd='',v=0,poll=false){
  if(lock.current){if(!poll)M('Обновление данных. Повтори нажатие.');return false}
  lock.current=true;const e=epoch.current
  if(!poll){B(true);M('')}
  try{
   const x=ble?await bluetooth(pin,cmd,v,tracking.current):await request(host,pin,cmd,v)
   if(e!==epoch.current)return false
   if(ble&&tracking.current&&Array.isArray(x.position)){
    const rows=trail.current,a=rows[rows.length-1],lat=x.position[0]/1e6,lon=x.position[1]/1e6
    if(!a||a[1]!==lat||a[2]!==lon)rows.push([new Date().toISOString(),lat,lon])
    if(rows.length>=5000){tracking.current=false;setRecord(false);M('Трек заполнен. Сохрани CSV.')}
   }
   if(x.event&&x.event!==seen.current)Vibration.vibrate([0,300,150,300])
   seen.current=x.event
   D(x);E('');if(!d){phone.stop();jump(0)};if(cmd&&!poll)M(x.flash?'Ошибка записи на плате':'Готово');return !x.flash
  }catch(ex){if(e===epoch.current){
   if(ble&&ex.message==='Ответ платы: CMD'){M('Команда сейчас недоступна');return false}
   release();phone.stop();D(null);jump(4);E(/PIN|Ответ|Нуж|Проверь|Разреши|Включи|BikeOS/.test(ex.message)?ex.message:ble?'Нет связи Bluetooth. Проверь режим BLE и сопряжение.':'Нет ответа. Проверь сеть BIKEOS, IP и разрешение локальной сети.')}return false}
  finally{lock.current=false;B(false)}
 }
 useEffect(()=>{Storage.getItem(key).then(x=>{if(x)R(JSON.parse(x));L(true)}).catch(()=>E('Не удалось прочитать журнал'))},[])
 useEffect(()=>{if(!d)return
  let next=Date.now()+2000
  const id=setInterval(()=>{
   if(AppState.currentState!=='active'||lock.current)return
   const now=Date.now(),fix=phone.pending.current
   if(fix&&phone.mode==='relay'&&d.version!=='4.2.0'&&now-Date.UTC(2000,0,1)-fix[0]<=2000){
    phone.pending.current=null
    send('phone',fix,true)
   }else if(now>=next)send('',0,true)
   else return
   next=now+(ble?1000:2000)
  },250)
  return()=>clearInterval(id)
 },[!!d,host,pin,phone.mode,ble])
 const gpsPanel=<Card>
  <Row><T b size={20}>GPS телефона</T><Icon name="navigate" size={22} color={phone.mode?lime:muted}/></Row>
  <T size={14} c={muted}>{d?'Координаты и скорость передаются на T-Display по '+(ble?'Bluetooth':'Wi-Fi')+'. При потере сигнала плата вернётся к модулю GPS.':'Спидометр без велокомпьютера. Координаты остаются на телефоне.'} Работает с открытым приложением.</T>
  {!!phone.info&&<T c={lime}>{phone.info}</T>}
  {phone.mode&&phone.ride.speed!=null&&<T c={lime}>Точность ±{phone.ride.accuracy} м · {phone.mode==='local'?'На телефоне':d?.gps==='TEL'?'На руле':'Ждём плату'}</T>}
  <Btn active={!phone.mode} title={phone.mode?'Остановить GPS':d?'Передавать на T-Display':'Включить GPS телефона'} on={()=>phone.mode?phone.stop():phone.start(!!d)}/>
 </Card>
 async function persist(list){try{await Storage.setItem(key,JSON.stringify(list));R(list);M('Журнал обновлён')}catch{E('Не удалось сохранить журнал')}}
 const level=d?rank(d.odo):0
 const command=(title,cmd,n,active=false)=><Btn key={title} title={title} active={active} disabled={busy} on={()=>send(cmd,n)}/>
 return <SafeAreaView style={{backgroundColor:ink,flex:1}}>{!!phone.mode&&<Awake/>}<StatusBar barStyle="light-content"/>
 <KeyboardAvoidingView style={{flex:1}} behavior={Platform.OS==='ios'?'padding':undefined}>
 <View style={{padding:18}}><Row><T b size={21}>Bike OS <T b size={21} c={lime}>connect</T></T><Pressable onPress={()=>jump(4)}><Row><Icon name={ble?'bluetooth':'wifi'} size={17} color={d?lime:muted}/><T size={13} c={d?lime:muted}>{d?(ble?'BLE':'BIKEOS'):'Офлайн'}</T></Row></Pressable></Row></View>
 {!!d?.event&&<Btn title={d.event==='MOVE'?'Движение велосипеда · снять с охраны':'Возможный удар · закрыть'} active on={()=>send('guard',0)}/>}
 {!!msg&&<T style={{paddingHorizontal:18}} c={lime}>{msg}</T>}
 <ScrollView ref={scroll} keyboardShouldPersistTaps="handled" contentContainerStyle={{padding:16,gap:14,paddingBottom:40}}>
 {!!err&&<T c="#ffad8b">{err}</T>}
 {tab===4&&!d&&<><T size={31} b>Подключение</T><Card><Icon name="bicycle" color={lime} size={52}/><T b size={20}>T-Display S3</T>
 <Row><Btn title="Bluetooth" active={ble} disabled={busy} on={()=>{setBLE(true);P('');E('')}}/><Btn title="Wi-Fi" active={!ble} disabled={busy} on={()=>{setBLE(false);P('');E('')}}/></Row>
 {ble?<T>На BikeOS 5.0 открой «Приложение» и удерживай B одну секунду. Введи PIN с экрана и подтверди системное сопряжение с BikeOS.</T>:<>
 <T>1. На плате открой «Приложение» и нажми B.</T><T>2. В настройках Wi-Fi телефона выбери BIKEOS и введи пароль с экрана платы. Останься в сети без интернета.</T><T>3. Вернись сюда и введи PIN.</T>
 <T c={muted}>IP велокомпьютера</T><TextInput style={s.input} value={host} onChangeText={H} autoCorrect={false} keyboardType="decimal-pad"/></>}
 <TextInput style={s.input} placeholder="PIN из 6 цифр" placeholderTextColor={muted} value={pin} maxLength={6} keyboardType="number-pad" onChangeText={P} secureTextEntry/>
 <Btn title={busy?'Подключение…':'Подключиться'} active disabled={busy||pin.length!==6} on={()=>send()}/></Card>
 <T size={14} c={muted}>{ble?'AtomS3 можно включить в меню платы.':'Перед подключением отключи музыку и пульт Atom в меню платы.'} Без платы открой «Поездка» для GPS телефона.</T></>}
 {tab===0&&!d&&<>
  {gpsPanel}
  <Card><Gauge speed={phone.ride.speed}/><Row><Metric title="Путь, км" value={phone.ride.km.toFixed(2)}/><Metric title="В движении" value={clock(phone.ride.time)}/></Row>
  <T>Максимум {phone.ride.max.toFixed(1)} км/ч</T>
  <Btn title="Сохранить снимок поездки" active disabled={!loaded||!phone.ride.time} on={()=>persist([{at:Date.now(),km:+phone.ride.km.toFixed(2),max:+phone.ride.max.toFixed(1),time:phone.ride.time},...rides].slice(0,200))}/>
  <Btn title="Сбросить на телефоне" on={()=>Alert.alert('Сбросить поездку на телефоне?','',[{text:'Отмена'},{text:'Сброс',onPress:phone.reset}])}/></Card>
 </>}
 {tab!==3&&tab!==4&&!d&&<Btn title="Подключить BikeOS" active on={()=>jump(4)}/>}
 {d&&d.alerts.length>0&&<Card><T b>{['Таймер','Пора отдохнуть','Будильник','Тренировка завершена','Цель достигнута','Пора попить','Пора на ТО','Цель дня','Цель недели','Цель месяца','Фокус завершён','Перерыв окончен'][d.alerts[0]]||'Уведомление'}</T>{command('Закрыть','dismiss',0)}</Card>}
 {d&&tab===0&&<>
 {d.version!=='4.2.0'?gpsPanel:<T c={muted}>Для передачи GPS телефона нужна BikeOS 4.3.0. Без подключения доступен отдельный спидометр.</T>}
 <Card><Row><T c={lime} b>GPS · {d.gps==='TEL'?'Телефон':d.gps}</T><T>{d.clock}</T></Row><Gauge speed={d.speed}/><Row><Metric title="Путь, км" value={d.dist.toFixed(2)}/><Metric title="В движении" value={clock(d.moving)}/></Row>
 <Row><Metric title="Средняя, км/ч" value={d.moving?(d.dist*3600000/d.moving).toFixed(1):'—'}/><Metric title="Макс., км/ч" value={d.peak}/></Row></Card>
 <Card><Row><Cat/><View style={{flex:1}}><T b size={19}>{ranks[level]}</T><T c={muted}>{d.odo} км · Уровень {level+1}</T></View></Row><Bar n={level===11?1:(d.odo-levels[level])/(levels[level+1]-levels[level])}/><T>{level===11?'Кот прошёл игру!':'До нового уровня '+(levels[level+1]-d.odo).toFixed(2)+' км'}</T></Card>
 <Btn title="Сохранить снимок поездки" active disabled={!loaded} on={()=>persist([{at:Date.now(),km:d.dist,max:d.peak,time:d.moving},...rides].slice(0,200))}/>
 <Card><T b>Спутники   {d.sat??'—'}    ·    Высота   {d.alt??'—'} м</T><T>Курс   {d.heading??'—'}°</T>{d.splits.map((n,i)=><Row key={i}><T>Километр {d.kmCount-i}</T><T c={lime}>{clock(n)}</T></Row>)}</Card></>}
 {d&&tab===1&&<><T size={30} b>Цели</T><T c={muted}>{d.dated?'Укажи цель в километрах. Ноль отключает цель.':'Ждём дату GPS. Цели можно менять уже сейчас.'}</T>{[0,1,2].map(i=><Goal key={i} {...{d,send,i}}/>)}</>}
 {d&&tab===2&&<>{ble&&<Extras {...{d,send,Btn,T,Row,s,Card,record,toggle,trail}}/>}<Card><T b>Таймер</T><T size={32}>{clock(Math.ceil(d.timer/1000)*1000)}</T><Row>{[5,15,25].map(n=>command(n+' мин','timer',60*n))}</Row>{command(d.run?'Пауза':'Старт','run',+!d.run,true)}</Card>
 <Card><T b>Секундомер</T><T size={32}>{clock(d.chrono)}</T><Row>{command(d.count?'Пауза':'Старт','chrono',+!d.count,true)}{d.count?command('Круг','lap',0):<Btn title="Сброс" on={()=>Alert.alert('Сбросить круги и время?','',[{text:'Отмена'},{text:'Сброс',onPress:()=>send('clear',0)}])}/>}</Row>{d.laps.map((n,i)=><T key={i}>{i+1} · {clock(n)}.{Math.floor(n%1000/100)}</T>)}</Card>
 <Btn title="Выбор экранов" on={()=>jump(5)}/></>}
 {tab===3&&<><T size={30} b>Журнал</T><T c={muted}>Последние 200 снимков на этом телефоне</T>{!rides.length&&<T>Подключись к плате и сохрани первую поездку.</T>}
 {rides.map((r,i)=><Card key={r.at}><T c={muted}>{new Date(r.at).toLocaleString('ru-RU')}</T><T size={25} b>{r.km} км   ·   {clock(r.time)}</T><T>Максимум {r.max} км/ч</T><Row><Btn title="Поделиться" on={()=>Share.share({message:'Bike OS connect · '+r.km+' км за '+clock(r.time)+' · максимум '+r.max+' км/ч'}).catch(()=>E('Отправка недоступна'))}/><Btn title="Удалить" on={()=>Alert.alert('Удалить снимок?','',[{text:'Отмена'},{text:'Удалить',onPress:()=>persist(rides.filter(x=>x.at!==r.at))}])}/></Row></Card>)}</>}
 {tab===5&&d&&<Screens {...{d,send,busy}} back={()=>jump(4)}/>}
 {tab===4&&d&&<><T b size={27}>BikeOS {d.version}</T><T c={muted}>{ble?'Bluetooth LE · 1 с':host+' · 2 с'}</T><Btn title="Отключиться" on={disconnect}/><Card><T b size={20}>Экраны на руле</T><T c={muted}>При запуске · {pages[d.cfg[6]]}</T><Btn title="Выбор экранов" active on={()=>jump(5)}/></Card>{configs.map(([title,...opts],i)=><Card key={title}><T b>{title}</T><View style={{flexDirection:'row',flexWrap:'wrap',gap:7}}>{opts.map((a,j)=>command(a,'cfg'+i,j,d.cfg[i]===j))}</View></Card>)}{command('Сохранить прогресс на плате','save',0)}</>}
 </ScrollView></KeyboardAvoidingView>
 <View style={[s.row,{gap:0,paddingVertical:10,borderTopWidth:1,borderColor:'#314042'}]}>{tabs.map(([icon,name],i)=><Pressable key={name} onPress={()=>jump(i)} style={{flex:1,alignItems:'center',gap:4}}><Icon name={icon} size={23} color={i===(tab===5?4:tab)?lime:muted}/><T size={11} c={i===(tab===5?4:tab)?lime:muted}>{name}</T></Pressable>)}</View>
 </SafeAreaView>
}
export default function App(){return <SafeAreaProvider><Main/></SafeAreaProvider>}
const s=StyleSheet.create({card:{backgroundColor:'#1c2526',borderRadius:23,padding:17,gap:15},row:{flexDirection:'row',alignItems:'center',justifyContent:'space-between',gap:9},btn:{backgroundColor:'#304041',minHeight:45,paddingHorizontal:13,borderRadius:15,justifyContent:'center',alignItems:'center'},input:{padding:14,backgroundColor:ink,borderColor:'#445455',borderWidth:1,borderRadius:13,color:white,fontSize:17},bar:{height:7,borderRadius:6,backgroundColor:'#394747',overflow:'hidden'}})
