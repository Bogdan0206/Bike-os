const {test}=require('node:test')
const assert=require('node:assert/strict')
const b=require('./bike')
test('format and ranks',()=>{
 assert.equal(b.clock(3681000),'01:01:21')
 assert.equal(b.rank(0),0);assert.equal(b.rank(5000),11)
 assert.equal(b.pages.length,22)
})
test('input boundaries',async()=>{
 await assert.rejects(b.request('example.com','123456'))
 await assert.rejects(b.request('192.168.4.1',''))
 assert.equal(b.valid({}),false)
})
test('real firmware handlers',async()=>{
 const {spawnSync}=require('node:child_process')
 const ip='192.168.4.1'
 global.fetch=async(url,o)=>{
 const path=new URL(url).pathname
 const req=o.method+' '+path+' HTTP/1.1\r\nHost: '+ip+'\r\n'+Object.entries(o.headers).map(([k,v])=>k+': '+v+'\r\n').join('')+'\r\n'
 const r=spawnSync(process.env.PYTHON||'python',['../kit/tests/connect.py'],{input:req,encoding:'utf8'})
 if(r.status)throw Error(r.stderr)
 const [status,data]=JSON.parse(r.stdout.trim().split('\n').pop())
 return {ok:status===200,status,json:async()=>data}
 }
 await assert.rejects(b.request(ip,'222222'),/PIN/)
 const send=(cmd,n)=>b.request(ip,'012345',cmd,n)
 const tel=await send('phone',sample)
 assert.equal(tel.gps,'TEL');assert.equal(tel.speed,18);assert.equal(tel.sat,null);assert.equal(tel.alt,123);assert.equal(tel.heading,42)
 assert.equal((await send()).version,'5.1.0')
 const selected=await send('screens',((1<<21)|1)*32+21)
 assert.equal(selected.screenMask,(1<<21)|1)
 assert.equal(selected.cfg[6],21)
 assert.equal((await send('page',19)).page,19)
 assert.equal((await send('cfg3',2)).cfg[3],2)
 assert.equal((await send('target0',17)).targets[0],17)
 assert.equal((await send('timer',1500)).timer,1500000)
 assert.equal((await send('chrono',1)).count,true)
})
const {packet,advance}=require('./phone')
const now=Date.UTC(2027,0,1)
const coords={latitude:1,longitude:-2,speed:5,heading:42,altitude:123,accuracy:6}
const sample=packet({timestamp:now,coords},now)
test('GPS quality, units, negative heading and missing optional values',()=>{
 assert.deepEqual(sample,[now-Date.UTC(2000,0,1),1000000,-2000000,500,42,123,6])
 for(const bad of [{accuracy:null},{accuracy:31},{speed:null},{speed:-1},{speed:50},{latitude:91},{longitude:NaN}]){
  assert.equal(packet({timestamp:now,coords:{...coords,...bad}},now),null)
 }
 assert.equal(packet({timestamp:now-3000,coords},now),null)
 assert.deepEqual(packet({timestamp:now,coords:{...coords,heading:-1,altitude:null}},now).slice(4),[-1,-9999,6])
})
test('local ride ignores duplicates, pauses and gaps',()=>{
 const a=advance({km:0,time:0,max:0},sample)
 const b=advance(a,[sample[0]+1000,...sample.slice(1)])
 assert.equal(b.speed,18);assert.equal(b.km,0.005);assert.equal(b.time,1000)
 assert.equal(advance(b,sample),b)
 assert.equal(advance(b,[sample[0]+5000,...sample.slice(1)]).km,b.km)
 assert.equal(advance(b,[sample[0]+2000,1,2,10]).time,b.time)
})
test('firmware timeout, UART fallback, midnight and bad packets',()=>{
 const {execFileSync}=require('node:child_process')
 execFileSync(process.env.PYTHON||'python',['../kit/tests/phone_test.py'])
})
test('BLE framing, PIN, GPS consent, camera and route screens',async()=>{
 const {exchange,points}=require('./wire')
 const {execFileSync}=require('node:child_process')
 async function run(cmd='',value=0,consent=0,pin='012345',audio=[]){
  let frames=[],result
  return exchange({
   async writeCharacteristicWithResponseForService(s,h,data){
    assert.ok(Buffer.from(data,'base64').length<=20)
    frames.push(data)
   },
   async readCharacteristicForService(){
    if(!result)result=JSON.parse(execFileSync(process.env.PYTHON||'python',['../kit/tests/gatt5.py'],{encoding:'utf8',input:JSON.stringify(frames)}).trim().split('\n').pop())
    return {value:result.shift()}
   }
  },99,[pin,cmd,value,62,5000,consent,audio])
 }
 await assert.rejects(run('',0,0,'999999'),/PIN/)
 assert.equal((await run('phone',sample)).position,null)
 const data=await run('phone',sample,1)
 assert.deepEqual(data.position,[1000000,-2000000])
 assert.equal(data.camera,0)
 assert.ok(b.valid(data))
 assert.equal((await run('track',points('1, 2\n3,4\n5,6\n7,8'))).page,21)
 assert.throws(()=>points('91, 23'))
 assert.equal((await run('screens',32)).screenMask,1)
 assert.equal((await run('guard',1)).guard,true)
 assert.equal((await run('',0,0,'012345',[2,'d09a','41',1,20,45])).music[1],'К')
})
