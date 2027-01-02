// Integer wire format shared with nav.GPS.mobile. Never put fixes in URLs or logs.
const epoch=Date.UTC(2000,0,1)
function packet(location, now=Date.now()){
 const {timestamp, coords:c}=location
 if(!Number.isFinite(timestamp)||timestamp<epoch||timestamp>=Date.UTC(2100,0,1)||
    now-timestamp>2000||timestamp>now+500||!c)return null
 const within=(v,min,max)=>Number.isFinite(v)&&v>=min&&v<=max
 if(!within(c.accuracy,0,30)||!within(c.latitude,-90,90)||!within(c.longitude,-180,180)||
    !within(c.speed,0,41.66))return null
 return [Math.round(timestamp-epoch),Math.round(c.latitude*1e6),Math.round(c.longitude*1e6),
   Math.round(c.speed*100),within(c.heading,0,360)?Math.round(c.heading)%360:-1,
   within(c.altitude,-500,10000)?Math.round(c.altitude):-9999,Math.ceil(c.accuracy)]
}
function advance(ride,fix){
 const [stamp,,,cm,,,accuracy]=fix
 if(ride.stamp>=stamp)return ride
 const speed=cm<56?0:cm*.036
 const dt=stamp-ride.stamp
 const move=dt<=2500&&speed&&ride.speed?dt:0
 return {stamp,speed,accuracy,km:ride.km+(move?(speed+ride.speed)*move/7200000:0),
  time:ride.time+move,max:Math.max(speed,ride.max)}
}
module.exports={packet,advance}
