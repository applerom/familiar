// A strip of field wraps behind the eye. Index the cut by distance walked,
// so a stalk laid down stays there when we step forward.
export type Light='rose'|'fog'|'yard'|'gold';
export type Field={w:number;h:number;time:number;walk:number;sweep:number;quality:number;light:Light;still:boolean;side:number;dew:number};
export function random(seed:number){
 return ()=>((seed=Math.imul(seed,1664525)+1013904223|0)>>>0)/4294967296;
}
export const clamp=(n:number)=>Math.max(0,Math.min(n,1));
const vertex=`#version 300 es
layout(location=0) in vec4 seed;
uniform vec4 eye; // width, height, time, distance
uniform vec4 cut; // edge travel, dew, yard, fog
uniform vec2 breeze;
out vec3 light;
void main(){
 float z=mod(seed.y+eye.w,5.);
 float d=z*.2;
 float t=d*d;
 float a=seed.z,b=seed.w;
 float x=.5+seed.x*(.52+t*.88);
 float y=.426+t*.74;
 float q=(x-.5)/(.19+t*.44);
 // Curved front of the last pass, and the one under the blade.
 float r=z-fract(eye.w)-3.28-.32*q*q+.18*(b-.5)+.07*sin(8.*q);
 float edge=cut.x-(.47-.5*q+.05*(r-.5)+.05*a);
 if(cut.z>.5)edge=cut.x-(.95-r);
 float fell=smoothstep(-.012,.135,edge)*step(0.,r);
 if(r>=1.)fell=1.;
 if(abs(q)>1.+.075*(a-.5))fell=0.;
 if(breeze.y==1. && q>1. && r>-.26+.35*sin(q*2.))fell=1.;
 // A negative side follows the neighbour's peg into the foreground.
 if(breeze.y<0.){
  float bank=y-.52+.16*breeze.y;
  if(bank>-.032+.047*a && x<.26+.245*breeze.y+.12*bank+.02*b)fell=1.;
 }
 if(breeze.y==2.){
  float aisle=(x-.465)/(.122+t*.206)+.5;
  fell=step(-2.,aisle)*step(aisle,2.)*step(.07+seed.z*.055,fract(aisle));
 }
 float s=sin(12.*x+7.*d+eye.z*1.6)+.45*sin(5.*x-4.*d+eye.z*.83);
 float h=(.024+.235*t)*(.44+.67*b+b*b*b*.33)*(1.-.6*cut.z);
 float lean=(a-.57)*.6+.1*s*breeze.x;
 float u=min(float(gl_VertexID/2)*.45,1.);
 bool head=b>.73 && a>.49;
 float v=float(gl_VertexID%2)*2.-1.;
 float width=(.39+(.56+a)*t*1.58)/eye.x*(1.-u*.86+fell*.29);
 if(head && gl_VertexID>=4)width*=(gl_VertexID<6?4.7:1.55);
 float ratio=clamp(eye.y/eye.x,.48,1.42);
 // The last handful bunches up against the left edge of the lane.
 float ridge=1.-smoothstep(-.97,-.45,q);
 float dx=h*ratio*(lean*u*(.13+u*.97)-fell*u*(.44+.56*a));
 if(cut.z==0. && breeze.y!=2.)dx=mix(dx,(-1.-q)*(.146+.21*t)*u,fell*ridge*.83);
 if(breeze.y==2.)dx*=.3;
 float dy=h*u*mix(-1.,-.24+.54*a+.17*sin(27.*b)+.16*u-.43*ridge*(1.-cut.z),fell);
 gl_Position=vec4((x+dx+width*v)*2.-1.,1.-2.*(y+dy),.95-1.6*d,1.);
 // Sunlight catches the tips and the drift of wind, with a low cool shadow underneath.
 float sun=max(0.,1.-abs(x-.64+.09*d)*2.65);
 float glint=pow(b,8.)*(a>.46?1.:.34);
 float mottled=.052*s+.043*sin(seed.x*55.+z*8.);
 float tone=clamp(.17+.37*a+sun*.21+.21*u-.34*t+mottled,0.,1.);
 vec3 low=mix(vec3(.045,.109,.137),vec3(.112,.206,.246),cut.w);
 vec3 high=mix(vec3(.67,.68,.295),vec3(.495,.685,.61),cut.w);
 if(cut.z>.5)high=vec3(.57,.74,.28);
 vec3 straw=mix(vec3(1.,.804,.423),vec3(.95,.922,.737),cut.w);
 vec3 col=mix(low,high,tone*tone);
 col+=u*(.65*glint+.18*sun)*straw;
 col=mix(col,straw*(.18+.44*a+.16*u+.11*sin(26.*x+9.*y)+.18*ridge)+vec3(0.,.04,.032),fell*.93);
 col+=vec3(.32,.23,.09)*fell*(1.-fell);
 vec3 air=mix(vec3(.99,.625,.405),vec3(.805,.813,.772),cut.w);
 if(cut.z>.5)air=vec3(.71,.74,.376);
 light=mix(col,air,(1.-smoothstep(.0,.68,d))*(.68+cut.w*.27));
 if(head && gl_VertexID>=4)light=mix(light,straw,.28*(1.-fell));
 if(gl_VertexID>=6 && a>.914 && b>.54 && cut.z==0.){
   light+=vec3(.94,.83,.66)*cut.y*(1.-fell)*max(0.,.54+.35*s);
 }
}`;
const fragment=`#version 300 es
precision mediump float;
in vec3 light;
out vec4 color;
void main(){color=vec4(light,1.);}`;

export function grass(canvas:HTMLCanvasElement){
 const g=canvas.getContext('webgl2',{alpha:true,antialias:false,depth:true});
 if(!g)return;
 const program=g.createProgram()!;
 for(const [type,src] of [[g.VERTEX_SHADER,vertex],[g.FRAGMENT_SHADER,fragment]] as const){
  const shader=g.createShader(type)!;
  g.shaderSource(shader,src);g.compileShader(shader);
  if(!g.getShaderParameter(shader,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(shader)||'grass');
  g.attachShader(program,shader);g.deleteShader(shader);
 }
 g.linkProgram(program);
 if(!g.getProgramParameter(program,g.LINK_STATUS))throw Error(g.getProgramInfoLog(program)||'grass');
 g.useProgram(program);
 const rand=random(13),seeds=new Float32Array(40000*4);
 for(let i=0;i<seeds.length;i+=4){
  seeds[i]=rand()*2.2-1.1;seeds[i+1]=rand()*5;seeds[i+2]=rand();seeds[i+3]=rand();
 }
 const buffer=g.createBuffer();
 g.bindBuffer(g.ARRAY_BUFFER,buffer);g.bufferData(g.ARRAY_BUFFER,seeds,g.STATIC_DRAW);
 g.enableVertexAttribArray(0);g.vertexAttribPointer(0,4,g.FLOAT,false,0,0);g.vertexAttribDivisor(0,1);
 g.enable(g.DEPTH_TEST);
 const loc=(s:string)=>g.getUniformLocation(program,s),eye=loc('eye'),cut=loc('cut'),breeze=loc('breeze');
 return {
  paint(f:Field){
   const {w,h,time,walk,sweep,quality,light,still,side}=f;
   const pix=Math.min(devicePixelRatio*1.27,1.8,Math.sqrt(1610000/(w*h)))*[1,.76,.76,.6,.54][quality];
   const width=Math.max(1,Math.round(w*pix)),height=Math.max(1,Math.round(h*pix));
   if(canvas.width!==width||canvas.height!==height){
    canvas.width=width;canvas.height=height;g.viewport(0,0,width,height);
   }
   g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);
   g.uniform4f(eye,Math.min(w,820),h,still?0:time,walk);
   g.uniform4f(cut,sweep*1.27-.06,f.dew,+(light==='yard'),+(light==='fog'));
   g.uniform2f(breeze,still?0:1,side);
   g.drawArraysInstanced(g.TRIANGLE_STRIP,0,8,Math.floor((w>700?35500:19800)*[1,1,.6,.42,.27][quality]));
  },
  free(){g.deleteBuffer(buffer);g.deleteProgram(program)}
 };
}

// Context-free version. The tall and cut planes are painted once. A moving
// clip reveals the stubble in the same frame as the pointer.
export type Ink=CanvasRenderingContext2D;
export function flatGrass(c:Ink,w:number,h:number,light:Light){
 const r=random(73),fog=light==='fog';
 function field(cut:boolean){
  const el=document.createElement('canvas');el.width=w;el.height=h;
  const g=el.getContext('2d')!;
  for(let i=0;i<8500;i++){
   const d=i/8500,x=r()*w,y=h*(.44+.65*d),s=h*(.03+d*.18)*(.42+r())*(light==='yard'?.46:1);
   g.strokeStyle=cut?'hsl(47 38% '+(26+r()*37)+'%)':'hsl('+(fog?163:72)+' 29% '+(20+30*r()+21*(1-d))+'%)';
   g.lineWidth=.8+d*3;g.beginPath();g.moveTo(x,y);g.lineTo(x+s*(cut?-.86:r()*.6-.3),y+s*(cut?.17:-1));g.stroke();
  }
  return el;
 }
 const whole=field(false),hay=field(true);
 return ({sweep,walk,side}:Field)=>{
  c.clearRect(0,0,w,h);c.drawImage(whole,0,0);
  c.save();c.beginPath();
  if(side===2){
   for(let i=0;i<4;i++){
    const a=w*(.24+i*.103),b=w*(.02+i*.19);
    c.moveTo(a,h*.42);c.lineTo(a+w*.09,h*.42);c.lineTo(b+w*.16,h);c.lineTo(b,h);c.closePath();
   }
  }else{
   const edge=light==='yard'?0:sweep;
   const x=w*(.875-edge*.75),y=h*(.63+walk%1*.22),ym=h*.851;
   const start=light==='yard'?ym+(y-ym)*sweep:y;
   c.moveTo(w*.115,ym);
   if(sweep>0){
    c.lineTo(light==='yard'?.115*w:x,ym);
    c.lineTo(light==='yard'?.115*w:x,start);
    c.quadraticCurveTo(light==='yard'?.51*w:(x+.875*w)/2,start-.056*h*sweep,.875*w,start);
   }else c.lineTo(.875*w,ym);
   if(side===1){c.lineTo(.88*w,y);c.lineTo(w,y-.04*h);c.lineTo(w,h)}
   c.lineTo(.98*w,h);c.lineTo(.02*w,h);
   if(side<0){
    c.lineTo(0,h);c.lineTo(0,h*(.52-.16*side));
    c.lineTo(w*(.26+.245*side),h*(.52-.16*side));c.lineTo(w*(.31+.245*side),h);
   }
  }
  c.clip();c.drawImage(hay,0,0);c.restore();
 };
}
