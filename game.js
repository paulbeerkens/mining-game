const $ = id => document.getElementById(id)
const KM_PER_MILE=1.609344
const mph=kmh=>(kmh/KM_PER_MILE).toFixed(1)
function distanceParts(metres){
  return metres>30.48 ? [(metres/(1000*KM_PER_MILE)).toFixed(3),'mi']
                      : [String(Math.round(metres/0.3048)),'ft']
}
function money(units,halfUnit=0){
  const fraction=String(units%100000).padStart(5,'0')
  // Preserve finer amounts from older saves without rounding the balance.
  return '$'+Math.floor(units/100000)+'.'+(halfUnit?fraction+'5':fraction.replace(/0$/,''))
}
const buildPrice=units=>'$'+(units/100000).toFixed(3)
const refundText=cell=>money(cell.refund)
const canvas=document.querySelector('canvas'), c=canvas.getContext('2d')
const dirs='ESWN', offsets=[1,12,-1,-12], arrows='→↓←↑'
const X=i=>i%12*100+50, Y=i=>Math.floor(i/12)*100+50
const dark='#191815', brass='#efb24c'
let state, selected='inspect', direction=0, hover=-1, focusCell=-1, phase=0, last=0
let moving=null
let payouts=[]
function box(x,y,w,h,color){
  c.fillStyle=color;c.fillRect(x,y,w,h)
}
function plate(x,y,w,h,light,mid,low){
  box(x,y,w,h,dark)
  box(x+2,y+2,w-4,h-4,low)
  box(x+2,y+2,w-6,h-7,light)
  box(x+4,y+5,w-8,h-10,mid)
}
function disc(x,y,r,color){
  c.fillStyle=color;c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fill()
}
function bolt(x,y){
  disc(x,y,3,dark);disc(x,y-1,2,'#bca98c');box(x-1,y-2,2,1,'#fff2c9')
}
function label(x,y,str,color='#fff1ce'){
  c.font='bold 16px monospace';c.textAlign='center'
  const w=c.measureText(str).width+14
  box(x-w/2,y-16,w,22,'#111413ed')
  c.fillStyle=color;c.fillText(str,x,y)
}
function rock(x,y,r,iron=false,stone=false){
  const colors=stone?['#36332c','#645d50','#938875','#c1af93']:
    iron?['#482318','#99472a','#d9794b','#ffb476']:['#0e1013','#25252b','#434650','#777b80']
  c.save();c.translate(x,y);c.scale(r/10,r/10)
  for(const [n,path] of [[0,[-11,2,-8,-7,2,-11,9,-7,11,4,4,10,-7,9]],
    [1,[-9,2,-7,-6,2,-9,8,-6,8,4,3,8,-6,7]],
    [2,[-9,2,-7,-6,2,-9,8,-6,3,0,-4,3]],
    [3,[-7,-5,2,-9,5,-7,-3,-5,-7,0]]]){
    c.beginPath();for(let i=0;i<path.length;i+=2)c.lineTo(path[i],path[i+1])
    c.fillStyle=colors[n];c.fill()
  }
  c.restore()
}
// Bake gravel, traces of grass and surveying marks once.
let seed=57
function rand(){seed=seed*16807%2147483647;return seed/2147483647}
function ground(){
  box(0,0,1200,700,'#696047')
  for(const r of [110,32,7,2]){
    for(let n=0;n<200000/r;n++){
      const x=rand()*1200,y=rand()*700
      c.globalAlpha=.025+rand()*.09
      disc(x,y,rand()*r,rand()<.5?'#262924':'#cebb8a')
    }
  }
  c.globalAlpha=1
  for(let n=0;n<800;n++){
    const x=rand()*1200,y=rand()*700
    disc(x,y+1,2,'#40392c88');disc(x,y,1.6,'#b6aa8788')
  }
  for(let i=0;i<84;i++){
    const x=X(i)-50,y=Y(i)-50
    box(x,y,100,1,'#f2e7cc48');box(x,y,1,100,'#f2e7cc48')
    box(x-4,y,9,1,'#ede6c8aa');box(x,y-4,1,9,'#ede6c8aa')
  }
  for(const [x,y] of [[15,16],[1190,18],[11,684],[1182,680],[1120,700],[0,312]]){
    for(let j=0;j<60;j++){
      const a=x+rand()*140-70,b=y+rand()*90-45
      c.strokeStyle=j%2?'#ab994d':'#505225'
      c.beginPath();c.moveTo(a,b);c.lineTo(a+rand()*18-9,b-rand()*24);c.stroke()
    }
    for(let j=0;j<16;j++)rock(x+rand()*102-51,y+rand()*70-35,rand()*15+4,false,true)
  }
}
ground()
const terrain=document.createElement('canvas')
terrain.width=1200;terrain.height=700
terrain.getContext('2d').drawImage(canvas,0,0)
function mine(iron,extraction){
  for(let j=0;j<12;j++)rock(Math.cos(j)*39,Math.sin(j)*31,15,false,true)
  box(-37,-32,74,69,'#100f0d')
  for(let j=0;j<8;j++)rock(-21+j%4*13,13+Math.floor(j/4)*10,8,iron)
  for(const x of [-39,25]){
    plate(x,-28,14,68,'#edb26c','#80512b','#432a20')
    plate(x-2,25,18,15,'#979284','#504942','#332a24');bolt(x+7,32)
  }
  plate(-45,-44,90,32,'#d4c4a0',iron?'#994831':'#426670','#242521')
  for(let x=-40;x<=38;x+=13){
    box(x,-41,3,25,'#191c1c99');box(x+3,-41,2,24,'#fff3d266');bolt(x+2,-37)
  }
  if(extraction){
    const {progress,target,active}=extraction
    // Recessed gauge across the roof, with a mark for each tenth.
    box(-42,-38,84,20,'#111514')
    box(-40,-36,80,16,'#363c38')
    box(-40,-36,80*progress/target,16,active?brass:'#93988d')
    for(let j=1;j<10;j++)box(-40+j*8,-36,1,16,'#15171099')
    if(!active)label(0,-23,'PAUSED')
  }
  const glow=c.createRadialGradient(-7,-6,2,-7,-6,26)
  glow.addColorStop(0,'#ffba38bb');glow.addColorStop(1,'#ffa22200')
  disc(-7,-6,26,glow);disc(-7,-6,6,'#ffda71');box(-16,-13,18,6,'#463327')
  label(0,57,iron?'IRON ORE':'COAL')
}
function ingot(x,y,r){
  box(x-r-1,y-r*.55-1,2*r+2,r*1.1+2,dark)
  box(x-r,y-r*.55,2*r,r*1.1,'#708998')
  box(x-r,y-r*.55,2*r,r*.4,'#edfaff')
  box(x-r,y-r*.15,r*.35,r*.7,'#bed6e2')
}
function compactCount(count){
  if(count<1000)return String(count)
  const suffix=['','k','M','B','T','Q']
  let tier=0
  while(count>=1000&&tier<suffix.length-1){
    count/=1000
    tier++
  }
  const scale=count<10?10:1
  return Math.floor(count*scale)/scale+suffix[tier]
}
function forge(cell){
  const hot=cell.coal&&cell.iron&&!cell.ready
  plate(-41,-28,82,69,'#ac9282','#82422f','#4d2b26')
  for(const x of [-26,9]){
    plate(x,-44,19,22,'#97a5a9','#464c52','#293136')
    box(x-2,-44,23,5,dark)
  }
  for(let y=-19;y<32;y+=13)box(-37,y,72,2,'#552d24')
  disc(0,6,26,dark);box(-26,6,52,25,dark)
  disc(0,6,20,hot?'#db4920':'#382523')
  box(-20,6,40,20,hot?'#db4920':'#382523')
  if(hot){
    for(let x=-14;x<=14;x+=7){
      const h=15+7*Math.sin(phase+x)
      box(x-3,24-h,7,h,'#ff9a28')
    }
    box(-16,18,32,6,'#fff59c')
  }
  plate(-35,26,70,13,'#b5babe','#596168','#323535')
  if(cell.ready)ingot(0,15,16)
  label(0,-18,compactCount(cell.iron)+' Fe','#ffb17c')
  label(0,44,compactCount(cell.coal)+' C','#d5e8f3')
  if(cell.ready)label(0,4,'BLOCKED','#ff9072')
}
function chest(f){
  plate(-41,-40,82,82,'#c9d6c8','#537376','#283a3b')
  plate(-30,-30,60,57,'#22201d','#100f0e','#879e95')
  const total=f.count??0
  for(let j=0;j<Math.ceil(total/f.capacity*16);j++)
    if(f.material==='iron_bar')ingot(-19+j%4*13,16-Math.floor(j/4)*12,6)
    else rock(-19+j%4*13,16-Math.floor(j/4)*12,7,j<Math.round(f.iron/f.capacity*16))
  for(const x of [-34,34])for(const y of [-33,32])bolt(x,y)
  if(f.level)plate(-19,26,38,13,'#ffda72','#be7d26','#6a4619')
  label(0,57,total+'/'+f.capacity)
}
function shop(){
  plate(-40,-40,80,80,'#ffdb80','#bd7928','#663e19')
  for(let j=-33;j<33;j+=12)box(j,-33,6,12,dark)
  disc(0,4,22,dark);disc(0,4,19,brass)
  c.font='bold 31px monospace';c.textAlign='center';c.fillStyle='#613b1c';c.fillText('$',0,14)
  for(const x of [-34,34])for(const y of [-34,32])bolt(x,y)
  label(0,57,'SHOP',brass)
}
function belt(d,cell,f){
  const tier=cell.level
  c.rotate(d*Math.PI/2)
  box(-50,-29,100,58,dark)
  for(let y of [-27,20]){
    box(-50,y,100,7,['#907c60','#919a99','#7cabbc','#d5b059'][tier])
    for(let x=-42;x<50;x+=17)bolt(x,y+4)
  }
  const offset=cell.progress===cell.target?0:phase*f.belt_speeds[tier]%10
  for(let x=-50+offset;x<50;x+=10){
    box(x,-18,Math.min(8,50-x),36,['#574534','#53595a','#345569','#533f20'][tier])
    box(x,-18,1,36,['#a17c54','#aeb8b7','#97d8eb','#ffde88'][tier])
  }
  c.strokeStyle=cell.progress===cell.target?'#ff8060':'#ffcf65';c.lineWidth=5
  c.beginPath();c.moveTo(-6,-11);c.lineTo(6,0);c.lineTo(-6,11);c.stroke()
  if(cell.cargo){
    const slot=Math.min(4,Math.floor(5*cell.progress/cell.target))
    if(cell.cargo==='iron_bar')ingot(-40+20*slot,0,14)
    else rock(-40+20*slot,0,14,cell.cargo==='iron')
  }
}
function tile(i,t,f,cell){
  c.save();c.translate(X(i),Y(i))
  if(dirs.includes(t))belt(dirs.indexOf(t),cell,f)
  else{
    disc(7,10,46,'#17140f66')
    if(t==='B')chest(cell)
    else if(t==='F')forge(cell)
    else if(t==='$')shop()
    else if(cell.locked){
      c.globalAlpha=.6;mine(true);c.globalAlpha=1
      label(0,5,'LOCKED',brass)
    }else mine(t==='I',cell)
  }
  c.restore()
}
function track(f){
  if(!state)return
  if(state.factory.tiles!==f.tiles)payouts=[]
  for(const [i,cell] of Object.entries(f.cells)){
    const prior=state.factory.tiles[i]===f.tiles[i]?state.factory.cells[i].earned:0
    const delta=cell.earned-prior
    if(delta>0)payouts.push({i,delta,start:performance.now()})
  }
}
function placement(){
  return selected==='belt'?dirs[direction]:selected==='chest'?'B':selected==='shop'?'$':selected==='forge'?'F':'.'
}
function moveError(f,pos){
  if(pos<0||pos>=f.tiles.length)return 'Choose a square on the map.'
  if('CI'.includes(f.tiles[pos]))return 'Mines are fixed.'
  if(!moving)return f.tiles[pos]==='.'?'Select a belt, chest, forge or shop.':''
  if(f.tiles[pos]!=='.')return 'Choose an empty square.'
  const d=dirs.indexOf(moving.tile)
  if(d>=0){
    const end=pos+offsets[d]
    if(end<0||end>=f.tiles.length||Math.abs(end%12-pos%12)>1)return 'Belt would point off the map.'
  }
  return ''
}
function frame(t){
  requestAnimationFrame(frame)
  if(!state)return
  const f=state.factory
  phase+=Math.min(80,t-last)*.014*(state.pad.speed_kmh||0)*(1+f.boost/100)
  last=t
  c.drawImage(terrain,0,0)
  for(let i=0;i<f.tiles.length;i++){
    const v=f.tiles[i]
    if(v!=='.')tile(i,v,f,f.cells[i])
  }
  const removing=selected==='remove'
  if(hover>=0){
    const invalid=selected==='move'&&moveError(f,hover)
    box(X(hover)-49,Y(hover)-49,98,98,removing||invalid?'#ff453d66':selected==='move'?'#59d7c850':'#ffdf7938')
    if(moving&&!invalid){
      c.globalAlpha=.7
      const source=f.cells[moving.pos]
      tile(hover,moving.tile,f,dirs.includes(moving.tile)?{...source,cargo:'',progress:0}:source)
      c.globalAlpha=1
    }
    if(placement()!=='.'&&f.tiles[hover]==='.'){
      c.globalAlpha=.65
      tile(hover,placement(),f,{level:0,coal:0,iron:0,capacity:5,progress:0,target:1})
      c.globalAlpha=1
    }
  }
  if(focusCell>=0){
    c.strokeStyle=removing?'#ff7369':moving?'#83dfd2':brass;c.lineWidth=4
    c.strokeRect(X(focusCell)-48,Y(focusCell)-48,96,96)
  }
  if(removing && hover>=0 && f.cells[hover]?.refund!=null)
    label(X(hover),Math.max(20,Y(hover)-55),'+'+refundText(f.cells[hover]),'#ffafa3')
  payouts=payouts.filter(a=>t<a.start+1200)
  for(const {i,delta,start} of payouts)
    label(X(i),Math.max(20,Y(i)-25-(t-start)/24),'+'+money(delta),brass)
}
requestAnimationFrame(frame)
const hints={
  inspect:'Select a square to view its details and upgrades.',
  chest:'Place a buffer next to a mine or at the end of a belt.',
  belt:'Point away from a chest to draw stock. R rotates the belt.',
  forge:'Feed coal and iron ore by belt. Place a chest beside the forge or point a belt away from it.',
  shop:'Deliver items here for full price.',
  move:'',remove:''
}
$('prices').onclick=()=>{
  const list=$('priceList')
  list.hidden=!list.hidden
  $('prices').setAttribute('aria-expanded',String(!list.hidden))
}
function toolLabels(f){
  $('belt').textContent='Belt '+arrows[direction]+' · '+buildPrice(f.belt)
  $('chest').textContent='Chest · '+buildPrice(f.chest)
  $('forge').textContent='Forge · '+buildPrice(f.forge)
  $('shop').textContent='Shop · '+buildPrice(f.shop)
  hints.move='Select a belt, chest, forge or shop to move for free. Mines are fixed.'
  if(moving){
    const warning=dirs.includes(moving.tile)?'Moving this belt discards its cargo. ':''
    hints.move=warning+'Choose an empty square. Esc or select the original square to cancel.'
  }
  hints.remove='Dismantling refunds '+f.refund_percent+'% of the building and upgrade costs. Contents are lost.'
  $('hint').textContent=hints[selected]
  for(const id of Object.keys(hints))$(id).classList.toggle('active',id===selected)
}
function inspector(){
  const {factory:f,pad:p}=state
  const i=focusCell,t=f.tiles[i],cell=f.cells[i]
  const gauge=$('gauge'),buy=$('buy')
  const empty=$('empty')
  gauge.hidden=buy.hidden=empty.hidden=true
  $('location').textContent=i<0?'Inspect':String.fromCharCode(65+i%12)+(1+Math.floor(i/12))
  let title='Select a square',summary='',info='',action=''
  if(t==='.')title='Empty ground'
  if(cell){
    const {level,price,progress,target}=cell
    const speeds=dirs.includes(t)?f.belt_speeds:f.mine_speeds
    const speed=p.speed_kmh||0, mult=speeds[level]
    const rate=m=>speed*1000/60*(1+f.boost/100)*m/(target/100)
    const factors=mph(speed)+' mph × '+(1+f.boost/100).toFixed(2)+' incline × '+mult+' level speed'
    if(t==='B'){
      title='Chest · Level '+(level+1)
      const material=cell.material==='iron'?'iron ore':cell.material==='iron_bar'?'iron bars':cell.material
      summary=cell.count+' / '+cell.capacity+' stored · '+(material?material+' only':'Accepts any one item type')
      if(material==='mixed')summary=cell.coal+' coal · '+cell.iron+' iron ore · Empty to accept new items'
      info='Overflow pays '+f.overflow_percent+'% of shop price. Chest sales: '+cell.sold+' items · '+money(cell.earned)
      if(material)info+=' Empty to change item type.'
      gauge.hidden=false;gauge.max=cell.capacity;gauge.value=cell.count
      empty.hidden=false
      empty.disabled=pending||!material
      empty.textContent=cell.count?'Empty chest · +'+money(cell.payout):material?'Clear item type':'Empty chest'
      action='Expand to '+cell.next_capacity
    }else if(t==='F'){
      const missing=[]
      if(!cell.coal)missing.push('coal')
      if(!cell.iron)missing.push('iron ore')
      title='Forge · '+(cell.ready?'Output blocked':missing.length?'Waiting for '+missing.join(' and '):'Smelting')
      const stock=n=>n.toLocaleString()+'/'+cell.capacity.toLocaleString()
      summary='Iron ore (Fe) '+stock(cell.iron)+' · Coal (C) '+stock(cell.coal)+' · Bars made '+cell.bars.toLocaleString()
      if(price!=null)action='Expand to '+cell.next_capacity.toLocaleString()+' each'
      info='1 coal + 1 iron ore → 1 bar per '+target/100+' production metres. Overflow at '+f.overflow_percent+'% · '+money(cell.earned)+' earned.'
      if(cell.ready)info+=' Add an adjacent bar chest or an outward belt.'
      gauge.hidden=false;gauge.max=target;gauge.value=cell.ready?target:progress
    }else if(t==='$'){
      title='Shop'
      summary=cell.sold+(cell.sold===1?' item':' items')+' sold · '+money(cell.earned)+' earned'
      info='Full price per delivery · Coal '+money(f.prices.coal)+' · Iron ore '+money(f.prices.iron)+' · Iron bar '+money(f.prices.iron_bar)
    }else if(cell.locked){
      title='Iron mine · Locked'
      summary='Unlock iron extraction'
      info='Place a chest beside the mine to collect iron ore.'
      action='Unlock iron'
    }else{
      const belt=dirs.includes(t),blocked=progress===target
      const next=speeds[level+1]
      const rateText=rate(mult).toFixed(2)+' items/min'
      gauge.hidden=false;gauge.max=target;gauge.value=progress
      if(belt){
        title=f.materials[level]+' belt '+arrows[dirs.indexOf(t)]+' · Level '+(level+1)
        const load=cell.cargo==='iron'?'Iron ore':cell.cargo==='iron_bar'?'Iron bar':cell.cargo?'Coal':'Empty'
        summary=rateText+' capacity · '+load+(blocked?' · Blocked':'')+' · '+cell.delivered+' delivered'
        info=factors+' · '+(target/100/0.3048).toFixed(1)+' production ft per tile.'+
          (blocked?' Clear the output to resume.':'')
        action='Upgrade to '+f.materials[level+1]
      }else{
        title=(t==='I'?'Iron':'Coal')+' mine · Level '+(level+1)
        summary='Depth '+distanceParts(cell.depth).join(' ')+' · '+(!cell.active?'Paused':blocked?'Output blocked':rateText)
        info=!cell.active?'Place a chest next to the mine to resume extraction. ':
          factors+' · Extraction '+Math.floor(progress/target*100)+'%'
        action='Level '+(level+2)+' · ×'+next
      }
      if(next)info+=' Next level at this pace would handle '+rate(next).toFixed(2)+' items/min.'
    }
    if(price!=null){
      buy.hidden=false;buy.disabled=pending||f.coins<price
      buy.textContent=action+' · '+money(price)
    }
  }
  $('title').textContent=title
  $('summary').textContent=summary
  $('description').textContent=info
}
function choose(id){
  if(!state)return
  moving=null
  selected=id;$('error').textContent='';toolLabels(state.factory)
}
for(const id of Object.keys(hints))$(id).onclick=()=>choose(id)
$('rotate').onclick=()=>{direction=(direction+1)%4;choose('belt')}
document.addEventListener('keydown',e=>{
  if(e.ctrlKey||e.altKey||e.metaKey||e.repeat)return
  if(e.key==='Escape'){choose('inspect');return}
  if(e.target?.matches?.('input,select,textarea,[contenteditable]'))return
  if(e.key.toLowerCase()==='m')choose('move')
  if(e.key.toLowerCase()==='r')$('rotate').click()
})
function cell(e){
  const r=canvas.getBoundingClientRect()
  return Math.floor((e.clientX-r.left)*12/r.width)+12*Math.floor((e.clientY-r.top)*7/r.height)
}
canvas.onpointermove=e=>{if(e.pointerType==='mouse')hover=cell(e)}
canvas.onpointerleave=()=>hover=-1
canvas.onclick=e=>{
  if(!state)return
  const pos=cell(e),f=state.factory,previous=f.tiles[pos]
  if(selected==='move'){
    if(moving?.pos===pos){choose('inspect');return}
    const error=moveError(f,pos)
    if(error){$('error').textContent=error;return}
    if(moving){
      const source=moving
      choose('inspect')
      api('move',{...source,dest:pos})
      return
    }
    moving={pos,tile:previous}
    toolLabels(f)
  }
  focusCell=pos
  $('error').textContent=''
  inspector()
  if(selected==='inspect'||selected==='move')return
  api('build',{pos,tile:placement(),previous})
}
// Physical commands bypass the game request queue. Never retry a lost reply.
let padToken=null,padBusy=false,padError=''
function padPanel(){
  const ctl=state?.treadmill
  $('treadmill').hidden=!ctl
  if(!ctl)return
  const live=ctl.ready&&state.pad.status==='connected'&&!state.pad.stale
  if(!padBusy&&(!ctl.enabled||!live))padToken=null
  const active=!!padToken&&live
  const disabled=padBusy||ctl.busy||!live
  $('padPin').hidden=active||!ctl.require_pin
  $('padButtons').hidden=!active||ctl.hold
  $('enablePad').disabled=disabled||!!(active&&ctl.hold&&ctl.waiting)
  $('enablePad').textContent=active?(ctl.hold?'Re-enable':'Lock'):'Enable controls'
  $('padMessage').textContent=padBusy?'Waiting for confirmation…':
    padError||(!live?(ctl.config_error||ctl.message==='Pad control unavailable'?ctl.message:'Waiting for live pad data'):
    !active&&ctl.enabled?'Enabled in another session':active&&!state.pad.speed_kmh&&ctl.message==='Manual controls enabled'?'Start at the physical console':ctl.message)
  for(const name of ['speed','incline']){
    for(const index of [0,1]){
      const button=$(name+(index?'Up':'Down'))
      const target=ctl[name]?.[index]
      const value=target==null?'':name==='speed'?mph(target/100)+' mph':(target/10)+'%'
      button.textContent=(index?'+ ':'− ')+value
      button.disabled=disabled||!active||target==null
      button.onclick=()=>padCommand(name,target)
    }
  }
  $('pausePad').hidden=!!ctl.can_resume
  $('resumePad').hidden=!ctl.can_resume
  $('resumePad').disabled=disabled||!active||!ctl.can_resume
  $('pausePad').disabled=$('stopPad').disabled=disabled||!active
  const choices=ctl.speed_choices
  const picker=$('speedChoice')
  $('speedPicker').hidden=!choices
  if(choices&&!picker.options.length){
    picker.add(new Option('Target mph',''))
    for(const speed of choices)picker.add(new Option(mph(speed/100)+' mph',speed))
  }
  if(!active||!choices)picker.value=''
  picker.disabled=disabled||!active||!choices
  $('setSpeed').disabled=picker.disabled||!picker.value
  $('setSpeed').textContent=picker.value?'Set '+mph(Number(picker.value)/100)+' mph':'Set speed'
}
async function padCommand(action,target){
  if(padBusy||!state?.treadmill?.ready)return
  const body={action,target,token:padToken}
  if(action==='enable'&&state.treadmill.require_pin){
    body.pin=$('padPin').value.trim()
    $('padPin').value=''
    if(!body.pin){padError='Enter the PIN from settings.py or USB.';padPanel();return}
  }
  padBusy=true;padError=''
  padPanel()
  const abort=new AbortController(),timer=setTimeout(()=>abort.abort(),7000)
  try{
    const response=await fetch('/api/pad',{method:'POST',headers:{'Content-Type':'application/json'},
      signal:abort.signal,body:JSON.stringify(body)})
    const result=await response.json()
    if(!response.ok)padError=result.error||'Command rejected'
    padToken=result.token||null
  }catch(err){
    padToken=null
    padError='No response from ESP32. Check the physical console.'
  }finally{
    clearTimeout(timer)
    await api()
    padBusy=false
    padPanel()
  }
}
$('enablePad').onclick=()=>padCommand(padToken?(state.treadmill.hold?'resume':'lock'):'enable')
$('speedChoice').onchange=padPanel
$('setSpeed').onclick=()=>{
  const target=Number($('speedChoice').value)
  $('speedChoice').value=''
  if(target)return padCommand('set_speed',target)
}
$('resumePad').onclick=()=>padCommand('resume_belt')
$('pausePad').onclick=()=>padCommand('pause')
$('stopPad').onclick=()=>padCommand('stop')

let pending=false, queue=Promise.resolve()
function render(data){
  const {pad:p,factory:f,system:h}=data
  if(moving&&f.tiles[moving.pos]!==moving.tile){
    moving=null
    $('error').textContent='Map changed. Select a building again.'
  }
  track(f)
  state=data
  padPanel()
  $('boost').textContent='+'+f.boost+'%'
  toolLabels(f)
  inspector()
  const show=(id,value)=>$(id).textContent=value
  show('mode',data.mode)
  show('overflowHeading','Overflow · '+f.overflow_percent+'%')
  for(const item of ['coal','iron','iron_bar']){
    show(item+'Shop',money(f.prices[item]))
    show(item+'Overflow',money(f.overflow_prices[item]))
  }
  show('speed',p.speed_kmh==null?'–':mph(p.speed_kmh))
  const [distance,unit]=distanceParts(p.session_distance_m)
  show('distance',distance)
  show('distanceUnit',unit)
  show('padDistance',p.distance_m==null?'':'Lifetime '+distanceParts(p.distance_m).join(' '))
  show('steps',p.session_steps??'–')
  show('padSteps',p.steps==null?'':'Lifetime '+p.steps)
  show('grade',p.incline?.toFixed(1)??'–')
  show('coins',money(f.coins,f.half_unit))
  const connected=p.status==='connected'
  show('status',connected?(p.stale?'Connected · Waiting for pad data':'Pad connected'):'Pad · '+p.status)
  $('status').className=connected&&!p.stale?'ok':''
  show('signal',(data.controls?'Simulated':'BLE scan')+' · '+(p.rssi==null?'No signal sample':p.rssi+' dBm · '+p.signal_age_s+'s ago'))
  $('wifi').hidden=h.heap==null
  show('wifi','Wi-Fi · '+(h.wifi==null?'No sample':h.wifi+' dBm · '+h.wifi_age_s+'s ago'))
  $('storage').hidden=!data.debug||h.flash_total==null
  show('stats',(h.heap==null?'':h.mhz+' MHz · heap '+Math.floor(h.heap/1024)+' KiB free · flash '+Math.floor(h.flash/1024)+' KiB free · ')+'Up '+h.uptime+'s')
  $('debug').hidden=!data.debug
  document.querySelector('.controls').hidden=!data.controls
  if(data.controls){
    if(document.activeElement!==$('s'))$('s').value=(data.controls.speed/KM_PER_MILE).toFixed(1)
    if(document.activeElement!==$('i'))$('i').value=data.controls.incline
    labels()
    $('step').disabled=!connected
    show('link',connected?'Disconnect':'Reconnect')
  }
}
$('checkSpace').onclick=async()=>{
  const button=$('checkSpace'),out=$('breakdown')
  button.disabled=true
  try{
    const response=await fetch('/api/storage')
    if(!response.ok)throw Error()
    const r=await response.json()
    const kib=n=>(n/1024).toFixed(1)+' KiB'
    const overhead=r.total-r.free-r.code-r.web-r.saves-r.libraries-r.other
    out.textContent=[
      'Flash free '+kib(r.free)+' of '+kib(r.total)+' · Change since startup '+kib(r.free-state.system.flash_at_start),
      'Game code and settings '+kib(r.code)+' · Web assets '+kib(r.web),
      'Save files '+r.saves+' bytes · Save generation '+r.writes,
      'Libraries '+kib(r.libraries)+' · Other files '+kib(r.other)+' · Total files '+r.files,
      'Allocation overhead and unaccounted space '+kib(overhead)
    ].join('\n')
  }catch(err){out.textContent='Flash usage unavailable. Try again.'}
  finally{button.disabled=false}
}
function labels(){
  $('sv').value=Number($('s').value).toFixed(1)+' mph'
  $('iv').value=$('i').value+' %'
}
// Serialize polls and actions. A new server can restart its revision at one.
function api(path='state',body){
  queue=queue.then(async()=>{
    const abort=new AbortController(), timer=setTimeout(()=>abort.abort(),4000)
    try{
      const response=await fetch('/api/'+path,{signal:abort.signal,...(body?{
        method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})})
      const data=await response.json()
      if(!response.ok){$('error').textContent=data.error;return}
      if(path==='move'&&selected==='inspect'&&focusCell===body.pos)focusCell=body.dest
      if(path==='reset'){
        moving=null
        payouts=[]
        focusCell=hover=-1
        selected='inspect'
        direction=0
      }
      if(body)$('error').textContent=''
      render(data)
    }catch(err){
      $('status').className=''
      $('status').textContent='Server offline · retrying'
      if(state){state.pad.speed_kmh=0;state.pad.status='offline';padToken=null;padPanel();inspector()}
      $('speed').textContent='–'
    }finally{clearTimeout(timer)}
  })
  return queue
}
$('buy').onclick=async()=>{
  const pos=focusCell, f=state.factory, cell=f.cells[pos]
  if(!cell)return
  pending=true
  inspector()
  await api('upgrade',{pos,tile:f.tiles[pos],level:cell.level,locked:!!cell.locked})
  pending=false
  inspector()
}
$('empty').onclick=async()=>{
  if(pending||state.factory.tiles[focusCell]!=='B')return
  pending=true
  inspector()
  await api('empty',{pos:focusCell,serial:state.factory.empty_serial})
  pending=false
  inspector()
}
for(const units of [100,1000,100000,1000000]){
  $('cash'+units).onclick=()=>api('cash',{units})
}
$('reset').onclick=()=>{
  const note=state.controls?'The simulation will stop.':'The walking pad will keep running.'
  if(confirm('Reset the entire factory to the starting layout? This permanently deletes the current saves, all buildings you placed, upgrades, funds, inventory and walk progress. '+note)){
    api('reset',{confirm:true})
  }
}
$('walk').onclick=()=>api('walk',{})
$('step').onclick=()=>api('sim',{add:10})
$('stop').onclick=()=>api('sim',{speed:0})
$('link').onclick=()=>api('sim',{connected:state.pad.status!=='connected'})
for(const [id,key] of [['s','speed'],['i','incline']]){
  $(id).oninput=labels
  $(id).onchange=()=>api('sim',{[key]:+$(id).value*(key==='speed'?KM_PER_MILE:1)})
}
async function poll(){await api();setTimeout(poll,500)}
poll()
