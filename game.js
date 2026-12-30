const $ = id => document.getElementById(id)
const KM_PER_MILE=1.609344
const mph=kmh=>(kmh/KM_PER_MILE).toFixed(1)
function walkTime(seconds){
  return [Math.floor(seconds/3600),Math.floor(seconds/60)%60,seconds%60]
    .map(n=>String(n).padStart(2,'0')).join(':')
}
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
function mine(iron,extraction,copper=false){
  for(let j=0;j<12;j++)rock(Math.cos(j)*39,Math.sin(j)*31,15,false,true)
  box(-37,-32,74,69,'#100f0d')
  for(let j=0;j<8;j++)rock(-21+j%4*13,13+Math.floor(j/4)*10,8,iron)
  for(const x of [-39,25]){
    plate(x,-28,14,68,'#edb26c','#80512b','#432a20')
    plate(x-2,25,18,15,'#979284','#504942','#332a24');bolt(x+7,32)
  }
  plate(-45,-44,90,32,'#d4c4a0',copper?'#318b81':iron?'#994831':'#426670','#242521')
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
  label(0,57,copper?'COPPER':iron?'IRON ORE':'COAL')
}
function ingot(x,y,r){
  box(x-r-1,y-r*.55-1,2*r+2,r*1.1+2,dark)
  box(x-r,y-r*.55,2*r,r*1.1,'#708998')
  box(x-r,y-r*.55,2*r,r*.4,'#edfaff')
  box(x-r,y-r*.15,r*.35,r*.7,'#bed6e2')
}
const short={iron:'Fe',coal:'C',copper:'Cu',iron_bar:'FeB',steel_bar:'St',gear:'FeG',copper_gear:'CuG',steel_gear:'StG',
  iron_toy:'FeT',copper_toy:'CuT',steel_toy:'StT',
  wire:'W',copper_bar:'CuB',motor:'M'}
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
function assembly(cell){
  const turning=cell.powered&&cell.loaded&&!cell.ready
  plate(-43,-37,86,76,'#9fd1d1','#376066','#183036')
  plate(-35,-29,70,51,'#588384','#1a292c','#749899')
  for(const [x,y,r,sign] of [[-13,0,14,1],[14,-10,10,-1]]){
    c.save();c.translate(x,y)
    if(turning)c.rotate(phase*sign/r)
    for(let i=0;i<8;i++){
      box(-3,-r-3,6,7,'#c3c9bd')
      c.rotate(Math.PI/4)
    }
    disc(0,0,r,'#acb9ae');disc(0,0,r-4,'#35494a');bolt(0,0)
    c.restore()
  }
  for(let x=-33;x<34;x+=11)box(x,27,7,5,turning?'#8aebbc':'#1e353d')
  label(0,46,cell.ready?'BLOCKED':'FACTORY',cell.ready?'#ff9072':'#a4e5d0')
}
function forge(cell,furnace=false){
  const hot=cell.powered&&cell.loaded&&!cell.ready
  plate(-41,-28,82,69,'#ac9282',furnace?'#536978':'#82422f','#4d2b26')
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
  if(cell.ready)product(0,15,16,cell.recipe)
  const keys=Object.keys(catalog.recipes[cell.recipe||'iron_bar'])
  if(furnace){
    label(0,-18,'STEEL',brass);label(0,44,compactCount(cell.bars||0)+' made')
  }else if(keys.length===2){
    keys.forEach((k,i)=>label(0,i?44:-18,compactCount(cell[k]||0)+' '+short[k],i?'#d5e8f3':'#ffb17c'))
  }else label(0,44,itemName(cell.recipe).toUpperCase())
  if(cell.ready)label(0,4,'BLOCKED','#ff9072')
}
function chest(f){
  plate(-41,-40,82,82,'#c9d6c8','#537376','#283a3b')
  plate(-30,-30,60,57,'#22201d','#100f0e','#879e95')
  const total=f.count??0
  for(let j=0;j<Math.ceil(Math.min(1,total/f.capacity)*16);j++)
    if(!['coal','iron','mixed'].includes(f.material))product(-19+j%4*13,16-Math.floor(j/4)*12,6,f.material)
    else rock(-19+j%4*13,16-Math.floor(j/4)*12,7,j<Math.round(f.iron/f.capacity*16))
  for(const x of [-34,34])for(const y of [-33,32])bolt(x,y)
  const count=total+'/'+f.capacity
  // Keep even a full 10000/10000 label inside the chest's tile.
  c.scale(Math.min(1,88/(count.length*10+14)),1)
  label(0,40,count,f.level?brass:'#fff1ce')
}
function shop(){
  plate(-40,-40,80,80,'#ffdb80','#bd7928','#663e19')
  for(let j=-33;j<33;j+=12)box(j,-33,6,12,dark)
  disc(0,4,22,dark);disc(0,4,19,brass)
  c.font='bold 31px monospace';c.textAlign='center';c.fillStyle='#613b1c';c.fillText('$',0,14)
  for(const x of [-34,34])for(const y of [-34,32])bolt(x,y)
  label(0,57,'SHOP',brass)
}
const rails=['#907c60','#919a99','#7cabbc','#d5b059']
const slats=['#574534','#53595a','#345569','#533f20']
const highlights=['#a17c54','#aeb8b7','#97d8eb','#ffde88']
function beltInput(tiles,i,d){
  const j=i-offsets[d]
  if(j<0||j>=tiles.length||Math.abs(j%12-i%12)>1)return '.'
  return tiles[j]
}
function beltSlats(tier,offset,start,end){
  for(let x=start+offset-10;x<end;x+=10){
    const left=Math.max(x,start),right=Math.min(x+8,end)
    if(right<=left)continue
    box(left,-18,right-left,36,slats[tier])
    if(x>=start)box(x,-18,1,36,highlights[tier])
  }
}
function beltCargo(cell,x,y){
  if(!cell.cargo)return
  if(!['coal','iron'].includes(cell.cargo))product(x,y,14,cell.cargo)
  else rock(x,y,14,cell.cargo==='iron')
}
function beltArrow(blocked){
  c.strokeStyle=blocked?'#ff8060':'#ffcf65';c.lineWidth=5
  c.beginPath();c.moveTo(-6,-11);c.lineTo(6,0);c.lineTo(-6,11);c.stroke()
}
function beltBend(cell,offset,slot,flip){
  // Local path enters from above and exits right. Reflect for the opposite turn.
  const tier=cell.level,quarter=Math.PI/2
  if(flip)c.scale(1,-1)
  c.translate(50,-50)
  function arc(r,width,color,from=0,to=quarter){
    c.beginPath();c.arc(0,0,r,Math.PI-to,Math.PI-from)
    c.strokeStyle=color;c.lineWidth=width;c.stroke()
  }
  arc(50,58,dark)
  for(const radius of [26.5,73.5]){
    arc(radius,7,rails[tier])
    const count=radius<50?3:7
    for(let j=0;j<count;j++){
      const angle=(j+.5)*quarter/count
      bolt(-radius*Math.cos(angle),radius*Math.sin(angle))
    }
  }
  const pitch=quarter/8
  for(let j=-1;j<8;j++){
    const start=(j+offset/10)*pitch
    const end=Math.min(quarter,start+.8*pitch)
    if(end<=0)continue
    arc(50,36,slats[tier],Math.max(0,start),end)
    if(start>=0)arc(50,36,highlights[tier],start,Math.min(quarter,start+.1*pitch))
  }
  c.save()
  const arrow=quarter*.68
  c.translate(-50*Math.cos(arrow),50*Math.sin(arrow))
  c.rotate(quarter-arrow)
  beltArrow(cell.progress===cell.target)
  c.restore()
  const angle=quarter*(slot+.5)/5
  c.translate(-50*Math.cos(angle),50*Math.sin(angle))
  if(cell.cargo?.endsWith('_toy')){
    c.rotate(quarter-angle)
    if(flip)c.scale(1,-1)
  }
  beltCargo(cell,0,0)
}
function belt(i,d,cell,f){
  const tier=cell.level
  c.rotate(d*Math.PI/2)
  const offset=!cell.powered||cell.progress===cell.target?0:phase*f.belt_speeds[tier]%10
  const slot=Math.min(4,Math.floor(5*cell.progress/cell.target))
  // Only an actual belt pointing into this square can create a side entry.
  const above=(d+1)%4,below=(d+3)%4
  const top=beltInput(f.tiles,i,above)===dirs[above]
  const bottom=beltInput(f.tiles,i,below)===dirs[below]
  const rear=beltInput(f.tiles,i,d)
  const straight=rear===dirs[d]||'BCIUFTA'.includes(rear)
  if(top!==bottom&&!straight){
    beltBend(cell,offset,slot,bottom)
    return
  }
  const start=top&&bottom&&!straight?-29:-50
  box(start,-29,50-start,58,dark)
  for(const side of [-1,1]){
    const y=side<0?-27:20
    if(side<0?top:bottom){
      c.save()
      c.rotate(-side*Math.PI/2)
      box(-50,-29,32,58,dark)
      for(const edge of [-27,20]){
        box(-50,edge,30,7,rails[tier]);bolt(-41,edge+4)
      }
      beltSlats(tier,offset,-50,-18)
      c.restore()
    }else{
      box(-50,y,100,7,rails[tier])
      for(let x=-42;x<50;x+=17)bolt(x,y+4)
    }
  }
  beltSlats(tier,offset,start,50)
  beltArrow(cell.progress===cell.target)
  beltCargo(cell,Math.max(start+10,-40+20*slot),0)
}
function tile(i,t,f,cell){
  c.save();c.translate(X(i),Y(i))
  if(dirs.includes(t)){
    if(!cell.splitter)belt(i,dirs.indexOf(t),cell,f)
    else{
      c.rotate(dirs.indexOf(t)*Math.PI/2)
      box(-50,-20,100,40,dark)
      beltSlats(cell.level,0,-50,50)
      plate(-21,-44,42,88,brass,'#795026',dark)
      label(0,-22,'↑');label(0,39,'↓')
      box(-19,-15,38,30,dark)
      label(0,6,'→',brass)
      beltCargo(cell,0,0)
    }
  }
  else{
    disc(7,10,46,'#17140f66')
    if(t==='B')chest(cell)
    else if(t==='X')landmark(false,f)
    else if(t==='R')landmark(true,f,cell)
    else if(t==='A')assembly(cell)
    else if(t==='F'||t==='T')forge(cell,t==='T')
    else if(t==='$')shop()
    else if(cell.locked){
      c.globalAlpha=.82;mine(true,null,t==='U');c.globalAlpha=1
      label(0,5,'LOCKED',brass)
    }else mine(t!=='C',cell,t==='U')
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
  return {lab:'R',furnace:'T',factory:'A',splitter:dirs[direction]}[selected] || (selected==='belt'?dirs[direction]:selected==='chest'?'B':selected==='shop'?'$':selected==='forge'?'F':'.')
}
function chestError(tiles,pos,tile,source=-1){
  const major='CIUX$FRTA'
  if(tile!=='B'&&!major.includes(tile))return ''
  const adjacent=i=>offsets.map(step=>i+step).filter(j=>
    j>=0&&j<tiles.length&&j!==source&&Math.abs(j%12-i%12)<=1)
  const buildings=i=>adjacent(i).filter(j=>major.includes(tiles[j])).length
  const conflict=tile==='B'?buildings(pos)>1:
    adjacent(pos).some(i=>tiles[i]==='B'&&buildings(i)>0)
  return conflict?'Only one major building per chest. Use a belt between them.':''
}
function moveError(f,pos){
  if(pos<0||pos>=f.tiles.length)return 'Choose a square on the map.'
  if('CIUX'.includes(f.tiles[pos]))return 'Mines and the warehouse are fixed.'
  if(!moving)return f.tiles[pos]==='.'?'Select a movable building.':''
  if(f.tiles[pos]!=='.')return 'Choose an empty square.'
  const d=dirs.indexOf(moving.tile)
  if(d>=0){
    const end=pos+offsets[d]
    if(end<0||end>=f.tiles.length||Math.abs(end%12-pos%12)>1)return 'Belt would point off the map.'
  }
  return chestError(f.tiles,pos,moving.tile,moving.pos)
}
function frame(t){
  requestAnimationFrame(frame)
  if(!state)return
  const f=state.factory
  phase+=Math.min(80,t-last)*.014*(state.pad.speed_kmh||0)*(1+f.boost/100)
  last=t
  c.drawImage(terrain,0,0)
  if(f.stalled)box(0,0,canvas.width,canvas.height,'#c91820a6')
  for(let i=0;i<f.tiles.length;i++){
    const v=f.tiles[i]
    if(v!=='.'){
      const cell=f.cells[i]
      tile(i,v,f,cell)
      if(dirs.includes(v)&&cell.unit===f.cells[focusCell]?.unit){
        c.strokeStyle='#75e5da';c.lineWidth=4
        c.strokeRect(X(i)-47,Y(i)-47,94,94)
      }
      if(cell.conflict)label(X(i),Y(i)+4,'!','#ff9388')
      if(cell.powered&&cell.unit===cell.uid)badge(X(i)+34,Y(i)-33)
    }
  }
  const removing=selected==='remove'
  if(hover>=0){
    const invalid=selected==='move'?moveError(f,hover):f.tiles[hover]==='.'&&chestError(f.tiles,hover,placement())
    box(X(hover)-49,Y(hover)-49,98,98,removing||invalid?'#ff453d66':selected==='move'?'#59d7c850':'#ffdf7938')
    if(moving&&!invalid){
      c.globalAlpha=.7
      const source=f.cells[moving.pos]
      tile(hover,moving.tile,f,dirs.includes(moving.tile)?{...source,cargo:'',progress:0}:source)
      c.globalAlpha=1
    }
    if(!invalid&&placement()!=='.'&&f.tiles[hover]==='.'){
      c.globalAlpha=.65
      tile(hover,placement(),f,{splitter:selected==='splitter',level:0,coal:0,iron:0,capacity:placement()==='B'?16:10,progress:0,target:1})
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
  lab:'Build one lab beside supply chests or at the end of a belt. Choose research and power the lab.',
  furnace:'Research steelmaking, then feed iron bars and coal by belt.',
  factory:'Assemble gears, toys, copper wire and motors. Inspect to choose a recipe.',
  inspect:'Select a square to inspect. Double-click, double-tap or press P to switch power.',
  chest:'One major building per chest. Belts can use any free side.',
  splitter:'Place on empty ground. Point up to three belts outward ahead and on either side. R rotates.',
  belt:'Point away from a chest to draw stock. R rotates the preview or the belt under the pointer.',
  forge:'Feed coal and iron ore by belt. Place a chest beside the forge or point a belt away from it.',
  shop:'Deliver items here for full price.',
  move:'',remove:''
}
$('prices').onclick=()=>{
  const list=$('priceList')
  list.hidden=!list.hidden
  $('prices').setAttribute('aria-expanded',String(!list.hidden))
}
function showStall(f){
  const banner=$('stall')
  let advice=''
  if(f.stalled){
    const lab=f.cells[f.tiles.indexOf('R')]
    const powered=Object.values(f.cells).filter(cell=>cell.powered)
    if(!powered.length)advice='Assign power to a machine or conveyor.'
    else if(lab?.powered&&!lab.project)advice='Choose a research project or move power.'
    else if(lab?.powered&&labSupplies(lab)==='full')advice='Free a lab material slot or move power.'
    else if(lab?.powered)advice='Restock the lab or move power.'
    else if(powered.some(cell=>cell.ready||cell.progress===cell.target&&cell.target))
      advice='Clear a blocked output or connect a receiver.'
    else if(powered.some(cell=>cell.active===false))advice='Connect a mine to a chest or powered belt.'
    else if(powered.some(cell=>cell.recipe))advice='Supply the missing ingredients or move power.'
    else advice='Supply the conveyor or move power.'
  }
  const text=advice?'Factory idle. '+advice:''
  if(banner.textContent!==text)banner.textContent=text
}
function toolPrice(id,name,units){
  const button=$(id),price=buildPrice(units)
  button.disabled=state.factory.coins<units
  if(button.textContent===name+' '+price)return
  const amount=document.createElement('span')
  amount.textContent=price
  button.replaceChildren(name+' ',amount)
}
function toolLabels(f){
  toolPrice('belt','Belt '+arrows[direction],f.belt)
  const unlocked=f.tech.includes('splitter')
  toolPrice('splitter',unlocked?'Splitter '+arrows[direction]:'Splitter 🔒',catalog.costs.splitter)
  $('splitter').title=unlocked?hints.splitter:'Research Belt splitter under Conveyors'
  if(!unlocked)$('splitter').disabled=true
  toolPrice('chest','Chest',f.chest)
  toolPrice('lab','Lab',catalog.costs.research_center)
  toolPrice('factory','Factory',catalog.costs.assembly_machine)
  toolPrice('furnace','Furnace',catalog.costs.steel_furnace)
  toolPrice('forge','Forge',f.forge)
  toolPrice('shop','Shop',f.shop)
  if($(selected).disabled)selected='inspect'
  hints.move='Select a movable building to move for free. Mines and the warehouse are fixed.'
  if(moving){
    const warning=dirs.includes(moving.tile)?'Moving this belt discards its cargo. ':''
    if($(selected).disabled)selected='inspect'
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
  $('labOverflow').hidden=$('efficiency').hidden=$('togglePower').hidden=$('configure').hidden=true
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
      title=cell.conflict?'Chest · Too many neighbors':'Chest · Level '+(level+1)
      const material=itemName(cell.material)
      summary=cell.count+' / '+cell.capacity+' stored · '+(material?material+' only':'Accepts any one item type')
      if(material==='mixed')summary=cell.coal+' coal · '+cell.iron+' iron ore · Empty to accept new items'
      info='Overflow pays '+f.overflow_percent+'% of shop price.'
      if(material)info+=' Empty to change item type.'
      if(cell.count>cell.capacity)info='Existing items retained. New deliveries sell at overflow prices until space opens up.'
      if(cell.conflict)info='Direct transfers paused. Leave only one major building beside this chest and use belts for the others.'
      info+=' Lifetime overflow · '+money(cell.overflow_earned)
      gauge.hidden=false;gauge.max=cell.capacity;gauge.value=cell.count
      empty.hidden=false
      empty.disabled=pending||!material
      empty.textContent=cell.count?'Empty chest · +'+money(cell.payout):material?'Clear item type':'Empty chest'
      action='Expand to '+cell.next_capacity
    }else if(t==='X'){
      title='Gold warehouse'
      summary=goldSummary(f)
      info='Purchased gold stays here permanently. Fill the warehouse to win.'
      option('Buy gold',openWarehouse)
    }else if(t==='R'){
      const project=catalog.research[cell.project]
      title=project?project.name:'Research center'
      const held=cell.stocked.map(k=>cell[k]+'/'+cell.capacity+' '+itemName(k))
      summary=held.join(' · ')||'Empty · Two materials, '+cell.capacity+' each'
      if(price!=null)action='Expand to '+cell.next_capacity.toLocaleString()+' each'
      empty.hidden=!held.length
      empty.disabled=pending
      empty.textContent='Sell material'
      const remaining=(target-progress)/100
      info=project?requirements(cell,project,progress)+' · '+researchMeters(progress,project)+
        (cell.powered&&speed&&supplied(cell,project.inputs)?' · '+Math.ceil(remaining*60/(speed*1000*(1+f.boost/100)))+' min left':''):'Choose a project. Feed by belt or place supply chests alongside.'
      if(Object.keys(cell.nearby).length)info+=' · Adjacent chests: '+ingredients(cell.nearby)
      info+=' · Overflow and sales '+money(cell.earned)
      if(target){gauge.hidden=false;gauge.max=target;gauge.value=progress}
      const overflow=$('labOverflow'),selling=cell.sell_overflow??true
      overflow.hidden=false
      overflow.textContent='Sell overflow · '+(selling?'On':'Off')
      overflow.setAttribute('aria-pressed',String(selling))
      overflow.onclick=()=>api('configure',{pos:i,uid:cell.uid,choice:selling?'overflow_off':'overflow_on'})
      if(!selling)info+=' · Full inputs hold deliveries on the belt.'
      option('Research',openResearch)
    }else if(catalog.machines[t]){
      const recipe=catalog.recipes[cell.recipe]
      title=machineName[t]+' · '+itemName(cell.recipe)
      summary=Object.keys(recipe).map(k=>itemName(k)+' '+(cell[k]||0)+'/'+cell.capacity).join(' · ')
      const efficiency=cell.efficiency||0
      if(cell.efficiency!=null)title+=' · Efficiency '+(efficiency+1)+' ×'+speeds[efficiency]
      if(cell.speed_price!=null){
        const upgrade=$('efficiency')
        upgrade.hidden=false
        upgrade.disabled=pending||(!cell.speed_requires&&f.coins<cell.speed_price)
        upgrade.textContent=cell.speed_requires?'Research '+catalog.research[cell.speed_requires].name:
          'Efficiency '+(efficiency+2)+' · ×'+speeds[efficiency+1]+' · '+buildPrice(cell.speed_price)
        upgrade.onclick=cell.speed_requires?openResearch:()=>api('efficiency',{pos:i,uid:cell.uid,level:efficiency})
      }
      info=recipeText(cell.recipe)+' per '+Number((target/100/speeds[efficiency]).toFixed(2))+' m · Made '+cell.bars+' · Overflow '+money(cell.earned)
      if(price!=null)action='Expand to '+cell.next_capacity.toLocaleString()+' each'
      if(cell.ready)info+=' · Add a compatible chest or outward belt.'
      gauge.hidden=false;gauge.max=target;gauge.value=cell.ready?target:progress
      if(catalog.machines[t].length>1)option('Recipe',()=>openRecipes(i))
    }else if(t==='$'){
      title='Shop'
      summary='Lifetime · '+cell.sold+(cell.sold===1?' item':' items')+' sold · '+money(cell.earned)+' earned'
      info='Full price per delivery · Coal '+money(f.prices.coal)+' · Iron ore '+money(f.prices.iron)+' · Iron bar '+money(f.prices.iron_bar)
    }else if(cell.locked){
      title=machineName[t]+' · Locked'
      summary='Requires '+(t==='I'?'iron':'copper')+' mining research'
      info='Supply the research center and assign it power.'
      option('View research',openResearch)
    }else{
      const belt=dirs.includes(t),blocked=progress===target
      const next=speeds[level+1]
      const rateText=rate(mult).toFixed(2)+' items/min'
      gauge.hidden=false;gauge.max=target;gauge.value=progress
      if(belt){
        title=f.materials[level]+(cell.splitter?' splitter ':' belt ')+arrows[dirs.indexOf(t)]+' · Level '+(level+1)
        const load=itemName(cell.cargo)||'Empty'
        summary=rateText+' capacity · '+load+(blocked?' · Blocked':'')+' · '+cell.delivered+' delivered'
        info=factors+' · '+(target/100/0.3048).toFixed(1)+' production ft per tile.'+
          (blocked?' Clear the output to resume.':'')
        if(cell.splitter)info+=' Alternates between outward belts ahead and on either side, skipping full belts.'
        action='Upgrade to '+f.materials[level+1]
      }else{
        title=machineName[t]+' · Level '+(level+1)
        summary='Depth '+distanceParts(cell.depth).join(' ')+' · '+(!cell.active?'Paused':blocked?'Output blocked':rateText)
        info=!cell.active&&cell.powered?'Place a chest next to the mine to resume extraction. ':
          factors+' · Extraction '+Math.floor(progress/target*100)+'%'
        action='Level '+(level+2)+' · ×'+next
      }
      if(next)info+=' Next level at this pace would handle '+rate(next).toFixed(2)+' items/min.'
    }
    if(cell.unit&&!cell.locked){
      powerButton(cell,f)
      title+=' · '+activity(cell,t,p)
    }
    if(cell.requires){
      info+=' · Requires '+catalog.research[cell.requires].name
      option('View research',openResearch)
    }else if(price!=null){
      buy.hidden=false;buy.disabled=pending||f.coins<price
      buy.textContent=action+' · '+buildPrice(price)
    }
  }
  $('title').textContent=title
  $('summary').textContent=summary
  $('description').textContent=info
}
function choose(id){
  if(!state)return
  clearTap(true)
  moving=null
  selected=id;$('error').textContent='';toolLabels(state.factory)
}
for(const id of Object.keys(hints))$(id).onclick=()=>choose(id)
$('rotate').onclick=()=>{direction=(direction+1)%4;if(state)toolLabels(state.factory)}
document.addEventListener('keydown',e=>{
  if(e.ctrlKey||e.altKey||e.metaKey||e.repeat)return
  if($('choices').open)return
  if(e.key==='Escape'){choose('inspect');return}
  if(e.target?.matches?.('input,select,textarea,[contenteditable]'))return
  if(e.key.toLowerCase()==='p'&&state)toggleUnit(state.factory.cells[focusCell])
  if(e.key.toLowerCase()==='m')choose('move')
  if(e.key.toLowerCase()==='d')choose('remove')
  if(e.key.toLowerCase()==='r'&&state){
    if((selected==='belt'||selected==='splitter')&&(hover<0||state.factory.tiles[hover]==='.')){
      $('rotate').click()
      return
    }
    if(hover<0)return
    const previous=state.factory.tiles[hover],d=dirs.indexOf(previous)
    if(d<0)return
    if(lastTap?.pos===hover)clearTap()
    api('build',{pos:hover,tile:dirs[(d+1)%4],previous})
  }
})
function cell(e){
  const r=canvas.getBoundingClientRect()
  return Math.floor((e.clientX-r.left)*12/r.width)+12*Math.floor((e.clientY-r.top)*7/r.height)
}
canvas.onpointermove=e=>{if(e.pointerType==='mouse')hover=cell(e)}
canvas.onpointerleave=()=>hover=-1
// Use one gesture path for mouse and touch. The whole map is one canvas,
// so browser click counts alone cannot distinguish neighboring squares.
const tapWindow=400
let lastTap=null
function clearTap(commitRotation=false){
  const tap=lastTap
  lastTap=null
  if(tap?.rotate){
    clearTimeout(tap.timer)
    if(commitRotation)tap.rotate()
  }
}
function tapUnit(e,pos,unit){
  const twice=lastTap?.pos===pos&&lastTap.uid===unit.uid&&
    (e.timeStamp-lastTap.time<=tapWindow||e.detail===2)
  clearTap(!twice)
  if(twice){
    toggleUnit(unit)
    return
  }
  lastTap={pos,uid:unit.uid,time:e.timeStamp}
  const previous=state.factory.tiles[pos],tile=placement()
  if(dirs.includes(previous)&&selected===(unit.splitter?'splitter':'belt')&&previous!==tile){
    // Wait for a possible second tap before changing the network topology.
    lastTap.rotate=()=>{
      if(state.factory.cells[pos]?.uid===unit.uid)api('build',{pos,tile,previous})
    }
    lastTap.timer=setTimeout(()=>clearTap(true),tapWindow)
  }
}
canvas.onclick=e=>{
  if(!state)return
  const pos=cell(e),f=state.factory,previous=f.tiles[pos]
  if(f.cells[pos]?.unit&&selected!=='move'&&selected!=='remove'){
    focusCell=pos
    $('error').textContent=''
    inspector()
    tapUnit(e,pos,f.cells[pos])
    return
  }
  clearTap(true)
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
  const error=previous==='.'&&chestError(f.tiles,pos,placement())
  if(error){$('error').textContent=error;return}
  api('build',{pos,tile:placement(),previous,splitter:selected==='splitter'})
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
let debugUnlocked=false
function debugPanel(data){
  const canToggle=data.debug&&!data.controls
  const visible=data.debug&&(data.controls!=null||debugUnlocked)
  const toggle=$('toggleDebug')
  toggle.hidden=!canToggle
  toggle.textContent=debugUnlocked?'Lock debug':'Unlock debug'
  toggle.setAttribute('aria-expanded',String(!!visible))
  $('debug').hidden=!visible
  $('storage').hidden=!visible||data.system.flash_total==null
}
$('toggleDebug').onclick=()=>{
  debugUnlocked=!debugUnlocked
  debugPanel(state)
}
let lastUpdate
setInterval(()=>{
  if(lastUpdate==null)return
  const age=performance.now()-lastUpdate
  $('updateAge').textContent=age>=1500?' · No dashboard update for '+Math.floor(age/1000)+' s':''
},500)
function render(data){
  const {pad:p,factory:f,system:h}=data
  if(moving&&f.tiles[moving.pos]!==moving.tile){
    moving=null
    $('error').textContent='Map changed. Select a building again.'
  }
  track(f)
  state=data
  powerBar(f)
  if($('choices').open&&$('choiceTitle').textContent==='Research center')refreshResearch(f)
  showStall(f)
  padPanel()
  $('boost').textContent='+'+f.boost+'%'
  toolLabels(f)
  inspector()
  const show=(id,value)=>$(id).textContent=value
  show('mode',data.mode)
  show('overflowHeading','Overflow · '+f.overflow_percent+'%')
  for(const item of Object.keys(f.prices)){
    if(!$(item+'Shop')){
      const row=document.querySelector('#priceList tbody').insertRow()
      row.insertCell().textContent=itemName(item)
      row.insertCell().id=item+'Shop';row.insertCell().id=item+'Overflow'
    }
    show(item+'Shop',money(f.prices[item]))
    show(item+'Overflow',money(f.overflow_prices[item]))
  }
  show('speed',p.speed_kmh==null?'–':mph(p.speed_kmh))
  const [distance,unit]=distanceParts(p.session_distance_m)
  show('distance',distance)
  show('distanceUnit',unit)
  function historyRows(id,key,format){
    const today=p['today_'+key]??0, previous=p['previous_'+key]??0
    show('today'+id,format(today))
    show('previous'+id,p.previous_day==null?'–':format(previous))
    show('pad'+id,format(p['lifetime_'+key]??0))
    $('today'+id).parentElement.classList.toggle('ahead',p.previous_day!=null&&today>previous)
  }
  historyRows('Distance','distance_m',m=>distanceParts(m).join(' '))
  show('walkTime',p.session_elapsed_s==null?'–':walkTime(p.session_elapsed_s))
  historyRows('Time','elapsed_s',walkTime)
  show('steps',p.session_steps??'–')
  historyRows('Steps','steps',n=>n.toLocaleString())
  show('grade',p.incline?.toFixed(1)??'–')
  show('coins',money(f.coins,f.half_unit))
  const connected=p.status==='connected'
  show('status',connected?(p.stale?'Connected · Waiting for pad data':'Pad connected'):'Pad · '+p.status)
  $('status').className=connected&&!p.stale?'ok':''
  show('signal',(data.controls?'Simulated':'BLE scan')+' · '+(p.rssi==null?'No signal sample':p.rssi+' dBm · '+p.signal_age_s+'s ago'))
  $('wifi').hidden=h.heap==null
  show('wifi','Wi-Fi · '+(h.wifi==null?'No sample':h.wifi+' dBm · '+h.wifi_age_s+'s ago'))
  debugPanel(data)
  const hardware=h.heap==null?[]:[
    h.cpu_percent!=null?'CPU '+h.cpu_percent+'%':
      h.loop_busy!=null?'Event loop busy ~'+h.loop_busy+'%':'CPU unavailable',
    h.mhz+' MHz',
    'Peak loop delay '+(h.loop_lag_ms==null?'–':h.loop_lag_ms+' ms'),
    'Chip '+(h.chip_c==null?'–':Math.round(h.chip_c)+' °C'),
    'heap '+Math.floor(h.heap/1024)+' KiB free',
    'flash '+Math.floor(h.flash/1024)+' KiB free'
  ]
  const now=performance.now()
  const age=ms=>ms==null?'–':ms+' ms'
  show('timing',[
    p.use_pad_time?'Production from speed × pad time':'Production from simulator distance',
    'Last pad packet '+age(p.packet_age_ms)+' ago',
    'Last distance change '+(p.distance_delta_m==null?'–':'+'+p.distance_delta_m+' m, '+age(p.distance_age_ms)+' ago'),
    'Screen update interval '+age(lastUpdate==null?null:Math.round(now-lastUpdate))
  ].join(' · '))
  $('updateAge').textContent=''
  lastUpdate=now
  show('stats',[...hardware,'Up '+h.uptime+'s'].join(' · '))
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
// Send a local calendar day and the actual time left on it, including DST.
function walkDay(){
  const now=new Date(), y=now.getFullYear(), m=now.getMonth(), d=now.getDate()
  return Date.UTC(y,m,d)/86400000+','+(new Date(y,m,d+1)-now)
}
// Serialize polls and actions. A new server can restart its revision at one.
function api(path='state',body){
  queue=queue.then(async()=>{
    const abort=new AbortController(), timer=setTimeout(()=>abort.abort(),4000)
    try{
      const response=await fetch('/api/'+path,{signal:abort.signal,...(body?{
        method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{headers:{'X-Walk-Day':walkDay()}})})
      const data=await response.json()
      if(!response.ok){$('error').textContent=data.error;return}
      if(path==='build'&&body.tile!=='.'&&selected!=='belt'&&placement()===body.tile)selected='inspect'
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
      if(path==='gold'&&data.factory.gold===catalog.goal)openWarehouse()
    }catch(err){
      $('status').className=''
      $('status').textContent='Server offline · retrying'
      if(state){
        state.pad.speed_kmh=0;state.pad.status='offline';padToken=null
        state.factory.stalled=false
        showStall(state.factory);padPanel();inspector()
      }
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
  if(pending)return
  const f=state.factory,pos=focusCell
  if(f.tiles[pos]==='R'){
    const root=dialog('Sell lab material at overflow price')
    const lab=f.cells[pos]
    for(const item of lab.stocked){
      const amount=lab[item]
      button(root,'Sell '+amount+' '+itemName(item)+' · +'+money(amount*f.overflow_prices[item]),
        ()=>act('empty',{pos,item,serial:f.empty_serial,amount,uid:lab.uid}))
    }
    return
  }
  if(f.tiles[pos]!=='B')return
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
let catalog
const machineName={I:'Iron mine',C:'Coal mine',U:'Copper mine',F:'Forge',R:'Research center',A:'Factory',T:'Steel furnace'}
const itemName=k=>({iron:'iron ore',copper:'copper ore',gear:'iron gear',wire:'copper wire'}[k]||(k||'').replaceAll('_',' '))
const available=(cell,k)=>(cell[k]||0)+(cell.nearby[k]||0)
const needsSpace=(cell,inputs)=>new Set([...cell.stocked,...Object.keys(inputs)]).size>2
const supplied=(cell,inputs)=>!needsSpace(cell,inputs)&&Object.keys(inputs).every(k=>available(cell,k)>0)
function requirements(cell,project,work){
  const target=project.distance*100
  let covered=10000
  const used=Object.entries(project.inputs).map(([k,n])=>{
    const count=Math.floor(work*n/target)
    covered=Math.min(covered,Math.floor((count+available(cell,k))*10000/n))
    return count+'/'+n+' '+itemName(k)
  })
  const percent=covered/100
  return 'Used '+used.join(' · ')+' · Stock covers up to '+percent+'%'
}
const ingredients=inputs=>Object.entries(inputs).map(([k,n])=>n+' '+itemName(k)).join(' + ')
const recipeText=k=>ingredients(catalog.recipes[k])+' → 1 '+itemName(k)
function toyCar(x,y,r,item){
  const paint=item==='copper_toy'?'#ff9145':item==='steel_toy'?'#599de5':'#d9e0e6'
  c.save()
  c.translate(x,y)
  c.scale(r/14,r/14)
  // A short two-door body with a stepped hood and contrasting glass.
  c.beginPath()
  c.moveTo(-16,5);c.lineTo(-16,-4);c.lineTo(-11,-5)
  c.lineTo(-7,-12);c.lineTo(4,-12);c.lineTo(10,-5)
  c.lineTo(16,-3);c.lineTo(16,5);c.closePath()
  c.lineJoin='round';c.lineWidth=3;c.strokeStyle='#101820';c.stroke()
  c.fillStyle=paint;c.fill()
  box(-7,-9,5,5,'#213c52')
  c.beginPath();c.moveTo(0,-9);c.lineTo(3,-9);c.lineTo(7,-4);c.lineTo(0,-4);c.fill()
  box(-6,-12,10,1.5,'#fff9df')
  box(-16,-2,3,4,'#d82d36');box(12,-2,4,4,'#fff6ab')
  box(-5,1,10,2,'#fff9df')
  for(const axle of [-10,10]){
    disc(axle,6,5.5,'#101820');disc(axle,6,2.5,'#e9f1f5')
  }
  c.restore()
}
function product(x,y,r,item){
  if(item==='copper'){rock(x,y,r,true);disc(x,y,r*.45,'#61cbb2');return}
  if(item.endsWith('_toy'))return toyCar(x,y,r,item)
  if(item.endsWith('gear')){
    const color=item.startsWith('copper')?'#ed995f':item.startsWith('steel')?'#829cbe':'#d4dad9'
    disc(x,y,r*.85,dark);disc(x,y,r*.68,color);disc(x,y,r*.3,dark)
    return
  }
  if(item==='wire'||item==='motor'){
    disc(x,y,r,dark);disc(x,y,r*.8,item==='wire'?'#e39656':'#70bcac')
    disc(x,y,r*.4,dark);return
  }
  ingot(x,y,r)
  if(item!=='iron_bar')box(x-r,y-r*.2,r*2,r*.6,item==='copper_bar'?'#ea9357':'#425471')
}
function badge(x,y){
  disc(x,y,15,dark);disc(x,y,12,'#ffda63')
  c.fillStyle=dark;c.beginPath()
  for(const [a,b] of [[3,-10],[-7,2],[-1,2],[-4,10],[7,-2],[1,-2]])c.lineTo(x+a,y+b)
  c.fill()
}
function labSupplies(cell){
  if(!cell.project)return 'idle'
  const inputs=catalog.research[cell.project].inputs
  if(!Object.keys(inputs).some(k=>available(cell,k)>0))return 'missing'
  if(needsSpace(cell,inputs))return 'full'
  return supplied(cell,inputs)?'ready':'short'
}
function researchFlask(cell){
  const status=labSupplies(cell),idle=status==='idle'
  const warning=!idle&&status!=='ready'
  const pad=state.pad
  const active=status==='ready'&&cell.powered&&cell.progress<cell.target&&
    pad.status==='connected'&&!pad.stale&&pad.speed_kmh>0&&last-lastUpdate<1500
  const cycle=(last%1600)/1600
  if(active){
    // Twin streams stay visible even before the flask has filled.
    c.save()
    c.shadowColor='#47ffe0';c.shadowBlur=5
    for(const side of [-1,1]){
      for(let i=0;i<6;i++){
        const brightness=(cycle+1-i/6)%1
        c.globalAlpha=.16+.84*(1-brightness)**2
        box(side*37-2,20-i*8,4,5,'#9effe6')
      }
    }
    c.restore()
  }
  const rim=idle?'#99acb1':status==='missing'?'#ff7864':warning?'#ffca57':'#ddfff7'
  const fraction=idle?0:Math.min(1,cell.progress/cell.target)
  const surface=24-31*fraction
  c.save()
  c.beginPath()
  c.moveTo(-7,-17);c.lineTo(-7,-7);c.lineTo(-24,18)
  c.quadraticCurveTo(-28,25,-19,25);c.lineTo(19,25)
  c.quadraticCurveTo(28,25,24,18);c.lineTo(7,-7);c.lineTo(7,-17)
  c.closePath()
  c.fillStyle='#101b22';c.fill()
  c.lineJoin='round';c.lineWidth=3;c.strokeStyle=rim;c.stroke()
  c.clip()
  if(fraction>0){
    box(-26,surface,52,25-surface,warning?'#b97532':'#18a99c')
    box(-26,surface,52,2,warning?'#ffda91':'#8bffda')
  }
  if(active){
    // Bubbles rise through the neck, underneath the progress text.
    for(let j=0;j<7;j++){
      const age=(cycle+j/7)%1
      const y=24-40*age
      const x=Math.sin(j*4+age*6)*(3+Math.max(0,y)*.55)
      c.globalAlpha=Math.min(1,age*8,(1-age)*6)
      disc(x,y,1.5+j%3*.55,y<surface?'#58ecda':'#cbfff3')
    }
  }
  c.restore()
  box(-11,-19,22,4,rim)
  c.save()
  c.font='bold 17px monospace';c.textAlign='center'
  const text=idle?'IDLE':Math.floor(cell.progress*100/cell.target)+'%'
  c.lineWidth=4;c.strokeStyle='#101b22';c.strokeText(text,0,17)
  c.fillStyle=idle?rim:'#fff';c.fillText(text,0,17)
  if(warning){
    disc(-28,-6,11,dark);disc(-28,-6,9,rim)
    c.fillStyle=dark;c.fillText('!',-28,0)
  }
  c.restore()
}
function landmark(lab,f,cell){
  plate(-42,-37,84,76,lab?'#98e5dd':'#f7cf7f',lab?'#336973':'#976737','#293536')
  plate(-34,-29,68,60,'#cbdad8','#19242a','#56666b')
  if(lab){
    researchFlask(cell)
    const held=cell.stocked||[]
    if(!held.length)label(0,46,'LAB','#96e7da')
    else held.slice(0,2).forEach((k,i)=>{
      const text=compactCount(cell[k])+' '+short[k]
      c.save()
      if(!i&&cell.powered){
        c.translate(-12,0)
        if(text.length>5)c.scale(.74,1)
      }
      label(0,i?45:-25,text,i?'#d5e8f3':'#96e7da')
      c.restore()
    })
  }else{
    for(let i=0;i<20;i++)box(-27+i%4*14,16-Math.floor(i/4)*10,12,7,
      i<Math.ceil(f.gold/catalog.goal*20)?brass:'#3d4344')
    label(0,48,'GOLD',brass)
  }
}
function activity(cell,t,pad){
  if(t==='R'){
    const reason={idle:'Choose project',full:'Free a material slot',missing:'No matching inputs',short:'Needs more supplies'}[labSupplies(cell)]
    if(reason)return reason+(cell.powered?'':' · No power')
  }
  if(!cell.powered)return 'No power'
  if(cell.ready||cell.target&&cell.progress===cell.target)return 'Output blocked'
  if(cell.recipe&&!cell.loaded)return 'Needs '+Object.keys(catalog.recipes[cell.recipe]).filter(k=>(cell[k]||0)<catalog.recipes[cell.recipe][k]).map(itemName).join(' + ')
  if('CIU'.includes(t)&&!cell.active)return 'Needs output'
  if(!pad.speed_kmh)return 'Walk to resume'
  return dirs.includes(t)&&!cell.cargo?'Waiting for cargo':'Running'
}
function anchor(uid){
  return Number(Object.keys(state.factory.cells).find(i=>state.factory.cells[i].uid===uid))
}
function unitName(uid){
  const i=anchor(uid), t=state.factory.tiles[i]
  const loc=String.fromCharCode(65+i%12)+(1+Math.floor(i/12))
  return (machineName[t]||'Conveyor')+' '+loc
}
function button(parent,text,fn){
  const b=document.createElement('button')
  b.textContent=text;b.onclick=fn;parent.append(b)
  return b
}
function option(text,fn){
  const b=$('configure')
  b.hidden=false;b.textContent=text;b.onclick=fn
}
function dialog(title){
  $('choiceTitle').textContent=title
  const root=$('options')
  root.replaceChildren()
  $('choices').showModal()
  $('choices').scrollTop=0
  return root
}
function act(path,data){
  $('choices').close()
  return api(path,data)
}
function toggleUnit(cell){
  clearTap()
  if(!cell?.unit)return
  if(cell.locked){$('error').textContent='Research this mine before assigning power.';return}
  const {power,slots}=state.factory, uid=cell.unit
  const set=replace=>act('power',{uid,on:!cell.powered,replace})
  if(cell.powered||power.length<slots)return set()
  if(slots===1)return set() // The engine transfers the current slot atomically.
  const root=dialog('Move power to '+unitName(uid))
  for(const from of power)button(root,'Release '+unitName(from),()=>set(from))
  button(root,'Cancel',()=>$('choices').close())
}
function powerButton(cell,f){
  const b=$('togglePower')
  b.hidden=false;b.onclick=()=>toggleUnit(cell)
  b.textContent='⚡ '+(cell.powered?'Release power':f.power.length<f.slots?'Power on':
    f.slots===1?'Move power from '+unitName(f.power[0])+' to '+unitName(cell.unit):'Choose power source')
}
function powerBar(f){
  const spare=f.slots-f.power.length
  $('powerCount').textContent='⚡ '+f.power.length+' / '+f.slots+' used'+(spare?' · '+spare+' slot'+(spare===1?'':'s')+' free':'')
  $('powerBar').classList.toggle('free',spare>0)
  const list=$('assignments'),key=f.power.map(unitName).join('|')+f.power.join(',')
  if(list.dataset.key!==key){
    list.dataset.key=key;list.replaceChildren()
    for(const uid of f.power){
      const pair=document.createElement('span')
      button(pair,unitName(uid),()=>{focusCell=anchor(uid);choose('inspect');inspector()})
      button(pair,'×',()=>api('power',{uid,on:false})).ariaLabel='Release '+unitName(uid)
      list.append(pair)
    }
  }
  if(document.activeElement!==$('slots'))$('slots').value=f.slots
  $('warehouse').textContent=f.gold===catalog.goal?'★ Warehouse full!':'Gold '+f.gold+' / '+catalog.goal
  const lab=f.cells[f.tiles.indexOf('R')]
  $('research').textContent='Research · '+(lab?.project?
    catalog.research[lab.project].name+' '+Math.floor(lab.progress*100/lab.target)+'%':f.tech.length+' complete')
}
function researchMeters(work,project){
  return 'Research meters: '+(work/100).toLocaleString()+' / '+project.distance.toLocaleString()
}
function openResearch(){
  const f=state.factory,pos=f.tiles.indexOf('R'),lab=f.cells[pos]
  const root=dialog('Research center')
  root.append('Research uses supplies as you walk. Partial batches earn partial progress.')
  if(!lab){
    root.append('Build a lab next to supply chests or at the end of a belt. Select a project and switch power to the lab.')
    button(root,'Place lab · '+buildPrice(catalog.costs.research_center),()=>{$('choices').close();choose('lab')}).disabled=$('lab').disabled
  }else{
    root.append('Stock includes adjacent chests. Each required material must be available to advance.')
    button(root,'Inspect lab',()=>{$('choices').close();focusCell=pos;choose('inspect');inspector()})
    button(root,'Pause',()=>act('configure',{pos,uid:lab.uid,choice:''})).id='pauseResearch'
  }
  const projects=document.createElement('div')
  projects.id='projects'
  root.append(projects)
  const groups=[
    ['Mining',['iron_mining','copper_mining']],
    ['Power','power'],['Mine efficiency','mine'],['Conveyors',['splitter','belt0','belt1','belt2']],
    ['Metalworking',['steelmaking','copper_smelting']],['Forge efficiency','smelting'],
    ['Manufacturing',['wire_making','motors']],['Factory efficiency','assembly'],
    ['Chest storage','chest'],['Machine and lab storage','forge']
  ]
  for(const [name,keys] of groups){
    const choices=Array.isArray(keys)?keys:Object.keys(catalog.research)
      .filter(k=>k.startsWith(keys)).sort((a,b)=>Number(a.slice(keys.length))-Number(b.slice(keys.length)))
    const group=document.createElement('details')
    const heading=document.createElement('summary')
    heading.textContent=name
    group.append(heading)
    projects.append(group)
    for(const choice of choices){
      const row=button(group,catalog.research[choice].name,()=>act('configure',{pos,uid:lab.uid,choice}))
      row.dataset.choice=choice
      row.append(document.createElement('small'),document.createElement('progress'))
    }
  }
  refreshResearch(f,true)
}
function refreshResearch(f,initial=false){
  const lab=f.cells[f.tiles.indexOf('R')],projects=$('projects')
  const pause=$('pauseResearch')
  if(pause){
    pause.hidden=!lab?.project
    if(lab?.project)pause.textContent='Pause '+catalog.research[lab.project].name
  }
  const rows=[...projects.querySelectorAll('button')]
  let best=null,bestScore=-1
  for(const row of rows){
    const key=row.dataset.choice,r=catalog.research[key]
    const missing=r.requires.filter(k=>!f.tech.includes(k))
    const done=f.tech.includes(key),current=key===lab?.project
    const work=current?lab.progress:lab?.['work_'+key]||0
    row.disabled=!!(!lab||done||current||missing.length)
    row.className=done?'complete':current?'current':missing.length?'locked':''
    row.firstChild.nodeValue=(done?'✓ ':current?'▶ ':'')+r.name
    const meter=row.querySelector('progress')
    meter.max=r.distance*100
    meter.value=work
    meter.hidden=done||(!current&&!work)
    row.querySelector('small').textContent=done?'Complete':
      (current||work?Math.floor(work/r.distance)+'% · ':'')+
      (lab?requirements(lab,r,work):ingredients(r.inputs))+' · '+researchMeters(work,r)+
      (missing.length?' · Requires '+missing.map(k=>catalog.research[k].name).join(', '):'')
    if(!row.disabled){
      // Prefer the second power slot, then unfinished or supplied short projects.
      const score=(key==='power2'?8:0)+(work?4:0)+(supplied(lab,r.inputs)?2:0)+1/r.distance
      if(score>bestScore){best=row;bestScore=score}
    }
  }
  if(best){
    best.classList.add('suggested')
    best.firstChild.nodeValue='Suggested next · '+best.firstChild.nodeValue
  }
  for(const group of projects.children){
    const done=group.querySelectorAll('.complete').length
    const total=group.querySelectorAll('button').length
    group.firstChild.dataset.count=done+' / '+total
    if(initial)group.open=!!group.querySelector('.current,.suggested')||(!lab&&group===projects.firstChild)
  }
}
function openRecipes(pos){
  const f=state.factory,cell=f.cells[pos],root=dialog('Select recipe')
  for(const choice of catalog.machines[f.tiles[pos]]){
    const tech=catalog.gates[choice],locked=tech&&!f.tech.includes(tech)
    button(root,recipeText(choice)+(locked?' · Requires '+catalog.research[tech].name:''),
      ()=>act('configure',{pos,uid:cell.uid,choice})).disabled=!!locked||choice===cell.recipe
  }
}
const goldSummary=f=>f.gold===catalog.goal?'Warehouse full! You won. Keep building and walking.':f.gold+' / '+catalog.goal+' bars · '+money(catalog.gold_price)+' each'
function openWarehouse(){
  const f=state.factory,root=dialog('Gold warehouse')
  root.append(goldSummary(f))
  const gauge=document.createElement('meter')
  gauge.max=catalog.goal;gauge.value=f.gold;root.append(gauge)
  const max=Math.min(catalog.goal-f.gold,Math.floor(f.coins/catalog.gold_price))
  root.append('Deposits are permanent. Balance '+money(f.coins))
  for(const [name,count] of [['Buy 1',1],['Buy 10',10],['Buy max ('+max+')',max]]){
    button(root,name+' · '+money(count*catalog.gold_price),()=>act('gold',{count,previous:f.gold})).disabled=!count||count>max
  }
}
$('warehouse').onclick=()=>{if(state)openWarehouse()}
$('research').onclick=()=>{if(state)openResearch()}
$('slots').onchange=()=>api('slots',{count:Number($('slots').value)})
$('resetSlots').onclick=()=>api('slots',{count:null})
async function poll(){
  const start=performance.now()
  try{
    if(!catalog)catalog=await (await fetch('/api/catalog')).json()
    await api()
  }catch(err){$('status').textContent='Waiting for factory server'}
  // Include request time in the interval. Keep requests serialized.
  setTimeout(poll,Math.max(100,500-(performance.now()-start)))
}
poll()
