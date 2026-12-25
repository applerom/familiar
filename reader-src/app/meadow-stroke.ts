import {clamp,type Field} from './meadow-grass';

// Only the follow-through runs on a clock. A hand that stops over the
// grass can hold the blade there, and a new gesture always takes priority.
export class Stroke {
 held=false;
 edge=0;
 private at=0;
 private released=0;
 private span=0;
 private start=0;
 private key=false;
 private base=0;
 private returnMs=0;
 private done=true;
 private sounded=false;
 constructor(private onCut:()=>void){}
 begin(step:number,keyboard:boolean){
  this.held=true;this.done=false;this.sounded=false;this.base=step;
  this.key=keyboard;this.at=performance.now();this.edge=0;
 }
 drag(distance:number){
  if(!this.held)return;
  this.edge=Math.max(this.edge,clamp(distance));
  if(!this.sounded&&this.edge>.016){this.onCut();this.sounded=true}
 }
 finish(slow:boolean,quick=false){
  if(!this.held)return;
  if(!this.sounded)this.onCut();
  this.held=false;this.start=this.edge;this.released=performance.now();
  this.span=64+(1-this.edge)*(slow?860:quick?328:490);
  this.returnMs=slow?1150:quick?438:665;
 }
 cancel(){this.done=true;this.held=false;this.edge=0}
 sample(f:Field,now:number,step:number){
  const elapsed=now-this.released;
  let home=0;
  if(this.held){
   if(this.key)this.drag(.88*clamp((now-this.at)/660));
  }else if(!this.done){
   const t=clamp(elapsed/this.span);
   this.edge=this.start+(1-this.start)*t*(2-t);
   const v=clamp((elapsed-this.span-48)/(f.still?115:this.returnMs));
   home=v*v*(3-2*v);
   if(home===1)this.cancel();
  }
  f.sweep=this.edge;
  f.walk=this.done?step:this.base+home;
  return {p:this.edge*(1-home),dip:Math.sin(home*Math.PI),moving:!this.done&&(!this.held||this.key&&this.edge<.88)};
 }
}
