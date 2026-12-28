const {test}=require('node:test')
const assert=require('node:assert/strict')
const b=require('./bike')
test('format and ranks',()=>{
 assert.equal(b.clock(3681000),'01:01:21')
 assert.equal(b.rank(0),0);assert.equal(b.rank(5000),11)
 assert.equal(b.pages.length,20)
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
 assert.equal((await send()).version,'4.2.0')
 assert.equal((await send('page',19)).page,19)
 assert.equal((await send('cfg3',2)).cfg[3],2)
 assert.equal((await send('target0',17)).targets[0],17)
 assert.equal((await send('timer',1500)).timer,1500000)
 assert.equal((await send('chrono',1)).count,true)
})
