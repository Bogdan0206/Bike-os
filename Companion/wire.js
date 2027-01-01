const {fromByteArray,toByteArray}=require('base64-js')
const uid=i=>'b10e050'+i+'-91a1-4b1d-bd0a-8a5468db7000'
function frames(seq,payload){
 const data=JSON.stringify(payload)
 if(data.length>480||/[^ -~]/.test(data))throw Error('Размер пакета BLE')
 const out=[]
 for(let i=0;i<data.length;i+=18){
  out.push(fromByteArray(Uint8Array.from([seq,(i/18)|(i+18>=data.length?128:0),...data.slice(i,i+18).split('').map(x=>x.charCodeAt(0))])))
 }
 return out
}
async function exchange(device,seq,payload){
 for(const data of frames(seq,payload))await device.writeCharacteristicWithResponseForService(uid(0),uid(1),data)
 let count=1,raw=''
 for(let j=0;j<count;j++){
  let buf
  for(let tries=0;tries<15;tries++){
   const c=await device.readCharacteristicForService(uid(0),uid(j+2))
   buf=toByteArray(c.value||'')
   if(buf.length>=3&&buf[0]===seq&&buf[1]===j)break
   buf=null
   await new Promise(r=>setTimeout(r,40))
  }
  if(!buf||buf[2]<1||buf[2]>4||(j&&buf[2]!==count))throw Error('Ответ BLE')
  count=buf[2]
  for(const byte of buf.slice(3))raw+='%'+byte.toString(16).padStart(2,'0')
 }
 const s=JSON.parse(decodeURIComponent(raw))
 if(s.error==='PIN')throw Error('Проверь PIN на экране платы')
 if(s.error)throw Error('Ответ платы: '+s.error)
 return s
}
function points(input){
 const list=input.trim().split(/\n+/).map(line=>line.trim().split(/[ ,;]+/).map(Number))
 if(list.length>12||list.some(row=>row.length!==2||!row.every(Number.isFinite)||Math.abs(row[0])>90||Math.abs(row[1])>180))throw Error('Введи от 1 до 12 точек, по одной на строку.')
 return list.map(row=>row.map(n=>Math.round(n*1e6)))
}
module.exports={uid,frames,exchange,points}
