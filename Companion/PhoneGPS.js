import {useRef,useState,useEffect} from 'react'
import {AppState} from 'react-native'
import * as Location from 'expo-location'
import {packet,advance} from './phone'
const empty={km:0,time:0,max:0,speed:null}

export default function usePhoneGPS(){
 const [mode,setMode]=useState(''),[info,note]=useState(''),[ride,show]=useState(empty)
 const run=useRef(0),watch=useRef(null),pending=useRef(null),last=useRef(0)
 function stop(reason=''){
  run.current++
  watch.current?.remove()
  watch.current=null
  pending.current=null
  last.current=0
  setMode('')
  show(prev=>({...prev,speed:null,stamp:undefined}))
  note(reason)
 }
 async function start(relay){
  stop()
  const id=run.current
  setMode(relay?'relay':'local')
  note('Запрашиваем доступ…')
  try{
   const permission=await Location.requestForegroundPermissionsAsync()
   if(id!==run.current)return
   if(!permission.granted)return stop('Разреши геопозицию при использовании в настройках телефона.')
   const enabled=await Location.hasServicesEnabledAsync()
   if(id!==run.current)return
   if(!enabled)return stop('Включи геолокацию на телефоне.')
   note('Ждём точную скорость GPS…')
   const sub=await Location.watchPositionAsync({
    accuracy:Location.Accuracy.Highest,timeInterval:1000,distanceInterval:0
   },location=>{
    if(id!==run.current||AppState.currentState!=='active')return
    const fix=packet(location)
    if(!fix){
     note('Нужны свежая скорость и точность до 30 м.')
     return
    }
    if(location.timestamp<=last.current)return
    last.current=location.timestamp
    pending.current=relay?fix:null
    show(prev=>advance(prev,fix))
    note('')
   },()=>{if(id===run.current)stop('GPS недоступен. Проверь разрешения и повтори.')})
   if(id!==run.current)sub.remove()
   else if(AppState.currentState==='background'){sub.remove();stop('GPS остановлен при сворачивании.')}
   else watch.current=sub
  }catch{if(id===run.current)stop('Не удалось запустить GPS телефона.')}
 }
 useEffect(()=>{
  const state=AppState.addEventListener('change',s=>{
   if(s==='background'&&watch.current)stop('GPS остановлен при сворачивании.')
  })
  const timer=setInterval(()=>{
   if(last.current&&Date.now()-last.current>2500){
    pending.current=null
    last.current=0
    show(prev=>({...prev,speed:null,stamp:undefined}))
    note('Сигнал потерян. Ждём GPS…')
   }
  },250)
  return ()=>{run.current++;state.remove();clearInterval(timer);watch.current?.remove()}
 },[])
 return {mode,info,ride,start,stop,pending,reset:()=>show(empty)}
}
