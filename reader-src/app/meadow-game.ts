import {type Field,type Ink,clamp} from './meadow-grass';
import {view} from './meadow-view';
import {Dew,scythe,verge} from './meadow-hand';
import {Stroke} from './meadow-stroke';
import {Chorus,type Calendar,lastYear,sounds} from './meadow-rhythm';
import {Mist,tussock} from './meadow-mist';
import {behind,handle,stake,town,children,mower} from './meadow-people';
import {yearAt,nearest,bank,point,marker,rows,river,rearView} from './meadow-river';
import {wash,glow} from './meadow-light';

type Phase='count'|'first'|'choice'|'second'|'lawn'|'window'|'mist'|'rise'|'answer'|'open';
export type Caption={place:string;title:string;sub:string;hint:string;actions:string[];phase:Phase;date?:string};
type Say=(id:string)=>string;
const air=(f:Field,c:Ink,depth:number)=>{
 const {w,h,time,still,quality}=f;
 c.save();
 c.globalAlpha=depth;
 c.fillStyle=wash(c,.255*h,.96*h,'#dbebe800','#d6e0d99c','#738d9024','#30566400');
 c.fillRect(0,.255*h,w,.72*h);
 if(quality<4){
  c.scale(1,.23);
  for(let i=0;i<5;i++){
   const x=(((still?0:time)*(.027+i*.004)+.37*i)%1.9-.45)*w;
   glow(c,x,h*(1.72+i*.24),w*.52,'#ecede680');
  }
 }
 c.restore();
};

export function playMeadow(stage:HTMLElement,cal:Calendar,say:Say,lang:string,caption:(v:Caption)=>void){
 let phase:Phase='count',step=0,notches=0,help=false,looking=false,seen=false;
 let changed=performance.now(),last=-Infinity,previous=-Infinity,duck=-Infinity,until=0,next:Phase|undefined;
 let year=cal.from,lane=-1,visited=false,selected=0,question=false,childAt=-Infinity;
 const strokes:number[]=[],behindMist=rearView(cal,strokes);
 let cursor=-1,startX=0,startY=0,key=false,pressed=false,touched=0,origin:Phase=phase;
 let caughtUntil=0,pressure=0,waiting=false;
 let recent='',alarm=0,nick=0;
 const song=new Chorus(),dew=new Dew(),blade=scythe(),mist=new Mist(stage),tracks=rows(cal);
 const cut=new Stroke(()=>{
  if(phase==='lawn')song.mark('reel',performance.now(),.5,.76);
  else song.slice();
  buzz(8);
 });
 function buzz(ms:number){if(!song.muted&&!document.hidden)navigator.vibrate?.(ms)}
 function map(){return phase==='rise'||phase==='open'}
 function marking(){return phase==='count'||phase==='window'||phase==='answer'}
 function mowing(){return phase==='first'||phase==='second'||phase==='lawn'||phase==='mist'}
 function quick(){return phase==='mist'&&step>=7&&cal.from+step<child-1}
 function end(){return phase==='mist'?cal.through-cal.from+1:phase==='lawn'?12:16}
 const child=cal.voices.find(v=>v.summer)?.summer??Infinity;
 function text(){
  const v:Caption={phase,place:'',title:'',hint:'',sub:'',actions:[]};
  const voice=tracks[lane];
  switch(phase){
   case 'count':
    v.place=say('place');
    v.title=say(notches===4?'self':'title');
    v.sub=looking?say('back'):notches===0?say('call'):'';
    v.hint=looking?'':say(!notches?'notch':notches===1&&!seen?'look':'count');break;
   case 'first':
    v.place=say('place');
    if(step===0){v.hint=say('swing');v.title=say('father')}
    if(step>1&&last-previous>3200)v.title=say('pace');
    if(looking)v.title=say('back');
    break;
   case 'choice':
    v.title=say('choice');v.actions=['help','rest'];break;
   case 'second':
    if(!step)v.title=say('last');
    break;
   case 'lawn':
    v.place=say('yard');
    if(!step){v.hint=say('push');v.title=say('kids')}
    break;
   case 'window':
    v.place=say('yard');v.title=say(notches===5?'baby':'fence');
    v.sub=notches<5?say('five'):'';
    v.hint=say(notches===5?'six':'count');break;
   case 'mist':
    if(!step)v.title=say('again');
    break;
   case 'rise':
   case 'open':
    if(!visited&&phase==='rise'){
     v.title=say('turn');v.sub=say('beside');v.hint=say('explore');
    }else{
     v.title=String(year);
     if(voice?.until&&sounds(voice,year)){
      v.sub=say(voice.sound);
      v.date=new Date(voice.until).toLocaleDateString(lang,{day:'numeric',month:'long',year:'numeric',timeZone:'UTC'});
     }else if(voice?.summer&&voice.summer===year)v.title=say('summer')+' '+year;
    }
     if(phase==='open')v.actions=['return','replay'];
    else if(question)v.actions=['question'];
    break;
   case 'answer':
    v.title=say('question');v.hint=notches?'':say('notch');
    if(notches)v.actions=['enough'];break;
  }
  const sig=JSON.stringify(v);
  if(sig!==recent){caption(v);recent=sig}
 }
 function change(to:Phase){
  phase=to;step=0;notches=0;changed=performance.now();next=undefined;until=0;looking=false;
  cut.cancel();song.clear();caughtUntil=pressure=0;waiting=false;mist.rainAt=-Infinity;duck=last=previous=-Infinity;
  if(to==='count'){strokes.length=0;help=seen=visited=question=false;lane=-1;childAt=-Infinity;year=cal.from}
  if(to==='rise'){
   song.sunrise(changed);
   alarm=window.setTimeout(()=>scene.queue(),11870);
  }
  if(to==='open'){visited=true;lane=-1}
  text();scene.queue();
 }
 function after(to:Phase,delay:number){
  next=to;until=performance.now()+delay;
 }
 function notch(){
  if(next)return;
  last=performance.now();notches++;
  song.mark('wood',last,.5,.68);buzz(13);
  if(phase==='count'&&notches===5)after('first',737);
  if(phase==='window'){
   if(notches===5)song.mark('baby',last+235,.74,.302);
   if(notches===6)after('mist',1122);
  }
  text();scene.queue();
 }
 function sweep(){
  if(!cut.held)return;
  const now=performance.now(),current=cal.from+step,small=phase==='mist'&&current>=child;
  cut.finish(small,quick());previous=last;last=now;
  step++;
  if(phase==='first'||(phase==='second'&&help))song.brothers(now);
  if(phase==='lawn'){
   if(step%3===1)song.mark('whistle',now+210,.46,.51);
   if(step===2||step===7||step===11){
    duck=now+134;
    const m=Math.min(scene.f.w*1.04,scene.f.h*.84);
    song.mark('duck',duck,.5+m/scene.f.w*(.315-.16*step/12),.59);
   }
  }
  if(phase==='mist'){
   strokes.push(clamp((now-touched)/892)*.62+cut.edge*.38);
   if(step===2)mist.rainAt=now;
   // Hold the last silence and the first small reply even for a hand
   // tapping faster than the mower can swing. Looking back stays live.
   if(current===child-1)caughtUntil=now+2920;
   if(current===child){childAt=now;caughtUntil=now+2210}
   song.together(cal,current,now);
  }
  if(step>=end())after(phase==='first'?'choice':phase==='second'?'lawn':phase==='lawn'?'window':'rise',small?2190:1460);
  text();scene.queue();
 }
 function listen(y:number,i:number,again=false){
  if(!again&&year===y&&lane===i&&visited)return;
  year=y;lane=i;
  const now=performance.now(),a=point(cal,y-cal.from+.5);
  if(!visited){
   selected=now;
   clearTimeout(alarm);alarm=window.setTimeout(()=>scene.queue(),2040);
  }
  visited=true;
  song.fade();song.clear();
  const voice=tracks[i];
  if(voice?.until&&sounds(voice,year)){
   song.mark(voice.sound,now,a,bank(cal,i));
   if(voice.sound==='duck'&&year===child)
    song.mark('reed',now+960,a,bank(cal,tracks.length-1));
  }else{
   song.mark('own',now,a,bank(cal,tracks.indexOf(undefined)));
   tracks.forEach((v,j)=>{
    if(v&&sounds(v,y)&&(v.sound!=='duck'||y===child)){
     const echo=lastYear(v)===year;
     song.mark(v.sound,now+(v.summer===year?932:echo?0:145+j*92),a,bank(cal,j),echo);
    }
   });
  }
  buzz(6);text();scene.queue();
 }
 function explore(x:number,y:number,again=false){
  const u=x/scene.f.w,v=y/scene.f.h;
  listen(yearAt(cal,u),nearest(cal,u,v),again);
 }
 function action(value:string){
  song.unlock();
  if(value==='rest'||value==='help'){help=value==='help';change('second')}
  if(value==='question')change('answer');
  if(value==='enough')change('open');
  if(value==='replay')change('count');
  stage.focus({preventScroll:true});
 }
 function look(on:boolean){
  if(looking===on)return;
  looking=on;
  if(on){seen=true;song.mark('wind',performance.now(),.79,.65)}
  text();scene.queue();
 }
 function down(x:number,y:number,keyboard:boolean){
  if(pressed||next)return;
  pressed=true;origin=phase;touched=performance.now();nick=marking()?.08:0;
  song.unlock();startX=x;startY=y;
  if(mowing()){
   waiting=touched<caughtUntil;
   if(!waiting)cut.begin(step,keyboard);
  }
  if(map()&&!keyboard)explore(x,y,true);
  scene.queue();
 }
 function move(x:number,y:number){
  if(!pressed||phase!==origin)return;
  if(map()){explore(x,y);return}
  const dx=startX-x,dy=y-startY;
  if(marking()){nick=clamp(.08+dy/55);scene.queue()}
  if(phase!=='lawn'&&dy>52&&dy>Math.abs(dx)*1.6&&(!cut.held||!cut.edge)){
   if(mowing()||phase==='count'&&notches>0&&(dy>95||Math.abs(startY/scene.f.h-.69)>.09)){
    look(true);
    if(cut.held)cut.cancel();
    return;
   }
  }
  if(looking||!mowing())return;
  const t=phase==='lawn'?-dy/Math.min(226,scene.f.h*.237):dx/(quick()?Math.min(scene.f.w*.402,328):Math.min(scene.f.w*.52,420));
  if(waiting)pressure=clamp(t);
  if(t>.006)cut.drag(t);
  scene.queue();
 }
 function up(cancel=false){
  if(!pressed)return;
  pressed=false;nick=0;pressure=0;
  if(waiting){waiting=false;look(false);scene.queue();return}
  if(looking){look(false);return}
  if(cancel||phase!==origin){cut.cancel();scene.queue();return}
  if(key&&phase==='answer'&&notches&&performance.now()-touched>670)action('enough');
  else if(marking())notch();
  else if(mowing())sweep();
 }
 function pointer(e:PointerEvent){
  if(!e.isPrimary||e.button!==0||key||cursor!==-1||(e.target as Element).closest('button,a'))return;
  cursor=e.pointerId;stage.setPointerCapture(cursor);
  down(e.clientX,e.clientY,false);
 }
 function drag(e:PointerEvent){if(e.pointerId===cursor)move(e.clientX,e.clientY)}
 function release(e:PointerEvent){if(e.pointerId===cursor){cursor=-1;up(e.type==='pointercancel')}}
 function keyboard(e:KeyboardEvent){
  if(cursor!==-1||e.altKey||e.ctrlKey||e.metaKey)return;
  const k=e.code;
  if((e.target as Element)?.closest?.('button,a')&&(k==='Enter'||k==='Space'))return;
  if(!['Space','ArrowLeft','ArrowRight','ArrowDown','ArrowUp','Enter'].includes(k))return;
  e.preventDefault();
  if(e.repeat&&!(map()&&k.startsWith('Arrow')))return;
  song.unlock();
  if(phase==='choice'){action(k==='ArrowRight'?'rest':'help');return}
  if(map()){
   if(k==='Space'||k==='Enter'){
    if(phase==='open')action('replay');
    else if(question||visited)action('question');
    else listen(child<=cal.through?child:cal.from,-1);
   }else if(k==='ArrowLeft'||k==='ArrowRight'){
    listen(Math.max(cal.from,Math.min(cal.through,year+(k==='ArrowLeft'?-1:1))),lane);
   }else listen(year,(lane+(k==='ArrowDown'?1:tracks.length-1)+tracks.length)%tracks.length);
   return;
  }
  if(k==='ArrowDown'){if(phase!=='lawn')look(true);return}
  if(k==='Enter'&&phase==='answer'&&notches){action('enough');return}
  if(k==='Space'||k==='Enter'){key=true;down(0,0,true)}
 }
 function keyup(e:KeyboardEvent){
  if(e.code==='ArrowDown')look(false);
  if(key&&(e.code==='Space'||e.code==='Enter')){up();key=false}
 }
 function blur(){
  cursor=-1;key=false;up(true);look(false);if(document.hidden)song.close();
 }
 let sample={p:0,dip:0,moving:false};
 function advance(f:Field,t:number){
  if(next&&t>=until)change(next);
  if(phase==='rise'&&!question&&(visited?t-selected>1960:t-changed>11800)){question=true;text()}
  f.light=phase==='lawn'||phase==='window'?'yard':phase==='mist'?'fog':map()||phase==='answer'?'gold':'rose';
  f.side=phase==='choice'||looking&&phase==='first'&&step>0?2:phase==='second'&&help&&step>0?1:0;
  if(waiting&&!looking&&t>=caughtUntil){
   waiting=false;cut.begin(step,key);cut.drag(pressure);pressure=0;
  }
  sample=cut.sample(f,t,step);
  f.dew=1;
  if(phase==='mist'){
   f.dew=.24+.76*clamp(f.walk/6)*clamp((30-f.walk)/15);
   if(!looking&&help&&f.walk>11&&f.walk<23)f.side=-(f.walk-11)/12;
  }
 }
 function paint(c:Ink,f:Field,t:number){
  const {w,h,still}=f,dt=t-changed,since=t-last;
  if(map()||phase==='answer'){
   if(visited&&map())marker(c,w,h,cal,year,lane);
   if(phase==='answer')handle(c,f,notches,clamp(1-since/410),true,nick);
   if(phase==='rise'&&dt<2800&&!still){
    c.save();c.globalAlpha=clamp(1-dt/2800);
    c.fillStyle=wash(c,0,h,'#566178','#fffdd1','#f9d693','#66746d');c.fillRect(0,0,w,h);c.restore();
   }
   const echo=song.draw(c,f,t);
   return echo||phase==='rise'&&!still&&dt<2800||since<540;
  }
  verge(c,f);
  if(phase==='count')air(f,c,.28);
  if(phase==='mist'){
   mist.draw(c,f,t,say('post'),looking);
   if(looking)behindMist(c,f);
   else tussock(c,f,caughtUntil-t,childAt>0,pressure);
   const elapsed=t-childAt;
   if(elapsed>906&&elapsed<3540&&!looking){
    c.save();c.globalAlpha=clamp((elapsed-906)/590)*clamp((3540-elapsed)/811);
    glow(c,w*.84,h*.563,Math.min(w,h)*.235,'#ffb76275');
    c.restore();
   }
  }
  if(phase==='first'||phase==='second'||phase==='choice'){
   const route=(f.walk+sample.p*.12)/16;
   stake(c,f,'',phase==='first'?.19+.67*route:phase==='choice'?.87:1-route*.9);
  }
  if(phase==='count'&&notches||looking&&phase!=='mist')behind(c,f,looking||notches>=2);
  if(phase==='lawn'||phase==='window'){
   stake(c,f,say('post'),.27);
   const a=t-duck;
   const flap=a<0||a>515?0:Math.sin(Math.PI*(a<155?a/155:a<350?1+(a-155)/195:2+(a-350)/165));
   children(c,f,phase==='window'?12:f.walk+sample.p,flap);
   if(phase==='window'&&notches===5)glow(c,w*.74,h*.31,Math.min(w,h)*.176,'#ffda74de');
  }
  if(mowing()&&!looking){
   if(phase==='lawn')mower(c,f,sample.p);
   else{blade(c,f,sample.p+pressure*.049,sample.dip);dew.draw(c,f,f.sweep)}
  }
  if(marking())handle(c,f,notches,clamp(1-since/420),false,nick);
  const echo=song.draw(c,f,t,looking);
  if(next&&until-t<440&&!still){
   c.fillStyle=next==='rise'?'#ffebad':'#30283a';c.globalAlpha=.81*clamp(1-(until-t)/440);c.fillRect(0,0,w,h);c.globalAlpha=1;
  }
  return !!next||echo||t<caughtUntil||t-mist.rainAt<2200||sample.moving||since<1200||t-childAt<3700||!still;
 }
 const scene=view(stage,paint,advance,(c,f)=>{
  if(f.light==='fog')mist.prepare(f);
  if(f.light==='yard')town(c,f.w,f.h);
  if(f.light==='gold')river(c,f.w,f.h,cal,help,strokes);
 });
 text();
 stage.addEventListener('pointerdown',pointer);stage.addEventListener('pointermove',drag);
 stage.addEventListener('pointerup',release);stage.addEventListener('pointercancel',release);
 window.addEventListener('keydown',keyboard);window.addEventListener('keyup',keyup);
 window.addEventListener('blur',blur);document.addEventListener('visibilitychange',blur);
 return {action,mute:(v:boolean)=>song.quiet(v),free(){
  clearTimeout(alarm);scene.free();song.close();
  stage.removeEventListener('pointerdown',pointer);stage.removeEventListener('pointermove',drag);
  stage.removeEventListener('pointerup',release);stage.removeEventListener('pointercancel',release);
  window.removeEventListener('keydown',keyboard);window.removeEventListener('keyup',keyup);
  window.removeEventListener('blur',blur);document.removeEventListener('visibilitychange',blur);
 }};
}
