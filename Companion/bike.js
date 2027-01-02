const pages=['Скорость + часы','Скорость','Крупные цифры','Спорт','Часы','К старту','Статистика','Данные GPS','Крупные часы + скорость','Стрелочные часы','Скорость за минуту','Скорость + музыка','Домой по прямой','Карта маршрута','Карта рядом','Спорт + комментарии','Дневная цель и прогноз','Темп на километре','Рекорды из архива','Велокот','Connect','Точки маршрута']
const ranks=['Котёнок','Ловец спиц','Усатый гонщик','Кот на цепи','Барон педалей','Шерсть по ветру','Кот в сапогах','Мурратонец','Мяуханик','Котомотор','Тигр трассы','Кот-легенда']
const levels=[0,1,5,10,25,50,100,250,500,1000,2500,5000]
const rank=km=>levels.reduce((n,k,i)=>km>=k?i:n,0)
const clock=ms=>[Math.floor(ms/3600000),Math.floor(ms/60000)%60,Math.floor(ms/1000)%60].map(n=>String(n).padStart(2,'0')).join(':')
function valid(s){
 return !!s&&['dist','peak','odo','moving','chrono','timer','page'].every(k=>Number.isFinite(s[k])&&s[k]>=0)&&
 (s.speed===null||Number.isFinite(s.speed))&&typeof s.gps==='string'&&Number.isInteger(s.page)&&s.page<(['5.0.0','5.1.0'].includes(s.version)?22:20)&&
 ['targets','progress','cfg','laps','splits','alerts'].every((k,i)=>Array.isArray(s[k])&&s[k].length>=([3,3,9,0,0,0][i])&&s[k].every(Number.isFinite))
}
async function request(host,pin,cmd='',value=0){
 if(!/^192\.168\.4\.(?:[1-9]|[1-9]\d|1\d\d|2[0-4]\d|25[0-4])$/.test(host))throw Error('Проверь IP в меню приложения')
 if(!/^[0-9]{6}$/.test(pin))throw Error('Введи 6 цифр PIN')
 const phone=cmd==='phone'
 if(phone&&(!Array.isArray(value)||value.length!==7||!value.every(Number.isSafeInteger)))throw Error('GPS')
 if(!phone&&cmd&&(!/^(?:screens|page|cfg[0-68]|target[012]|timer|run|chrono|lap|clear|save|dismiss)$/.test(cmd)||!Number.isInteger(value)))throw Error('Неизвестная команда')
 const c=new AbortController(),timeout=setTimeout(()=>c.abort(),4500)
 try{
 const r=await fetch('http://'+host+'/'+(phone?'phone/1':cmd?cmd+'/'+value:'state'),{method:cmd?'POST':'GET',headers:{...(phone?{'X-Bike-Fix':value.join(',')}:{}),'X-Bike-Pin':pin,'X-Bike':'1','Cache-Control':'no-cache'},signal:c.signal,redirect:'error'})
 if(r.status===403)throw Error('Проверь PIN на экране платы')
 if(!r.ok)throw Error('Ответ платы '+r.status)
 const s=await r.json()
 if(!valid(s)||!['4.2.0','4.3.0','5.0.0','5.1.0'].includes(s.version))throw Error('Нужен BikeOS 4.2.0, 4.3.0, 5.0.0 или 5.1.0')
 return s
 }finally{clearTimeout(timeout)}
}
module.exports={pages,clock,rank,levels,ranks,request,valid}
