export class Breath {
 private audio?:AudioContext;
 private noise?:AudioBuffer;
 private voices?:GainNode;
 // A travelling finger can cross a dozen years in a second. Only the
 // selected year should ring out, including its delayed summer reply.
 fade(){
  const group=this.voices,a=this.audio;
  if(!group||!a)return;
  group.gain.setTargetAtTime(0,a.currentTime,.009);
  this.voices=undefined;
 }
 quiet(on:boolean){if(on){this.muted=true;this.close()}else this.muted=false}
 muted=false;
 unlock(){
  if(this.muted)return;
  try{
   const a=this.audio??=new AudioContext();
   if(a.state==='suspended')void a.resume();
   if(!this.noise){
    this.noise=a.createBuffer(1,a.sampleRate,a.sampleRate);
    const data=this.noise.getChannelData(0);
    for(let i=0;i<data.length;i++)data[i]=Math.random()*2-1;
   }
  }catch{}
 }
 close(){void this.audio?.close();this.audio=undefined;this.noise=undefined;this.voices=undefined}
 play(freq:number,end:number,vol:number,duration:number,air=false,at=0,pan=0){
  const a=this.audio;
  if(this.muted||!a||!this.noise)return;
  const t=a.currentTime+at,g=a.createGain(),p=a.createStereoPanner();
  if(!this.voices){this.voices=a.createGain();this.voices.connect(a.destination)}
  p.pan.value=pan;g.connect(p).connect(this.voices);
  const attack=Math.min(duration*.24,air?.071:.038);
  g.gain.setValueAtTime(.00001,t);g.gain.linearRampToValueAtTime(vol,t+attack);
  g.gain.exponentialRampToValueAtTime(.00001,t+duration);
  const s=air?a.createBufferSource():a.createOscillator();
  if(s instanceof AudioBufferSourceNode){
   const f=a.createBiquadFilter();f.type='bandpass';f.Q.value=1.45;
   f.frequency.setValueAtTime(freq,t);f.frequency.exponentialRampToValueAtTime(end,t+duration*.76);
   s.buffer=this.noise;s.loop=true;s.connect(f).connect(g);
  }else{
   s.frequency.setValueAtTime(freq,t);s.frequency.exponentialRampToValueAtTime(end,t+duration);s.connect(g);
  }
  s.start(t);s.stop(t+duration+.01);
 }
 slice(){
  this.play(1300,5200,.39,.62,true,0,.37);
  this.play(3500,410,.48,.73,true,.09,-.24);
  this.play(820,185,.46,.88,true,.18,-.5);
  this.play(1570,1190,.025,.51,false,.093,-.25);
 }
}
