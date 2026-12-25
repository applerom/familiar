// Indexed by position only at authoring time. Pack a whole landscape in one draw.
export type Vec=[number,number,number];
export const {sin,cos,hypot,PI,max,min,abs,sqrt}=Math;
export const clamp=(n:number,lo=0,hi=1)=>max(lo,min(hi,n));
export function rng(seed:number){return ()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)}
export function mix(a:number,b:number,q:number){
 const ch=(n:number)=>Math.round(((a>>n)&255)*(1-q)+((b>>n)&255)*q);
 return (ch(16)<<16)|(ch(8)<<8)|ch(0);
}
export const tint=(a:number,q:number)=>mix(a,q>0?0xffea9e:0x15162b,abs(q));
export class Mesh {
 private data:Float32Array;
 private n=0;
 constructor(size=4096){this.data=new Float32Array(size)}
 private add(p:Vec,r:number,g:number,b:number,m:number){
  const a=this.data,i=this.n;this.n+=7;
  a[i]=p[0];a[i+1]=p[1];a[i+2]=p[2];a[i+3]=r;a[i+4]=g;a[i+5]=b;a[i+6]=m;
 }
 private x=0;private y=0;private z=0;private s=0;private c=1;
 place(x=0,y=0,z=0,angle=0,scale=1){
  this.x=x;this.y=y;this.z=z;this.s=sin(angle)*scale;this.c=cos(angle)*scale;
  return this;
 }
 point(a:number,b:number,d:number):Vec{
  return [this.x+a*this.c+d*this.s,this.y+b*hypot(this.c,this.s),this.z-a*this.s+d*this.c];
 }
 // Double-sided small surfaces. Orient the upward normals consistently on slopes.
 tri(a:Vec,b:Vec,c:Vec,color:number,material=0){
  const u=b[0]-a[0],v=b[1]-a[1],w=b[2]-a[2],i=c[0]-a[0],j=c[1]-a[1],k=c[2]-a[2];
  const nx=v*k-w*j,ny=w*i-u*k,nz=u*j-v*i,len=hypot(nx,ny,nz)||1;
  const light=clamp(.65+.32*abs(-.68*nx+.80*ny+.38*nz)/len+.14*abs(ny)/len,.54,1.22);
  const r=((color>>16)&255)*light/255,g=((color>>8)&255)*light/255,h=(color&255)*light/255;
  if(this.n+21>this.data.length){
   const buffer=new Float32Array(this.data.length*2);buffer.set(this.data);this.data=buffer;
  }
  this.add(a,r,g,h,material);this.add(b,r,g,h,material);this.add(c,r,g,h,material);
 }
 quad(a:Vec,b:Vec,c:Vec,d:Vec,color:number,m=0){this.tri(a,b,c,color,m);this.tri(c,d,a,color,m)}
 box(x:number,y:number,z:number,w:number,h:number,d:number,col:number,m=0){
  const p=(a:number,b:number,c:number)=>this.point(x+a*w/2,y+b*h/2,z+c*d/2);
  const a=p(-1,-1,-1),b=p(1,-1,-1),c=p(1,-1,1),e=p(-1,-1,1);
  const f=p(-1,1,-1),g=p(1,1,-1),i=p(1,1,1),j=p(-1,1,1);
  this.quad(a,b,c,e,col,m);this.quad(f,g,i,j,col,m);this.quad(a,b,g,f,col,m);
  this.quad(b,c,i,g,col,m);this.quad(c,e,j,i,col,m);this.quad(e,a,f,j,col,m);
 }
 // Tapered logs, spires and limbs share the same ring loft.
 rod(a:Vec,b:Vec,r:number,t:number,col:number,n=7,m=0){
  const dx=b[0]-a[0],dy=b[1]-a[1],dz=b[2]-a[2],l=hypot(dx,dy,dz)||1,ll=hypot(dx,dz);
  const u=ll?dz/ll:1,v=ll?-dx/ll:0;
  let p:Vec=a,q:Vec=b;
  for(let i=0;i<=n;i++){
   const k=i*2*PI/n,f=cos(k),g=sin(k)/l;
   const shift=(o:Vec,w:number)=>this.point(o[0]+w*(u*f+dy*v*g),o[1]+w*(dz*u-dx*v)*g,o[2]+w*(v*f-dy*u*g));
   const s=shift(a,r),e=shift(b,t);
   if(i){this.tri(p,s,q,col,m);if(t){this.tri(q,s,e,col,m);this.tri(q,e,this.point(...b),col,m)}}
   p=s;q=e;
  }
 }
 oval(x:number,y:number,z:number,w:number,h:number,d:number,col:number,n=7,m=0){
  const p=(a:number,k:number)=>this.point(x+w*cos(a)*.9,y+k*h,z+d*sin(a)*.9);
  const t=this.point(x,y+h,z),b=this.point(x,y-h,z);
  let u=p(0,.37),v=p(PI/n,-.39);
  for(let i=1;i<=n;i++){
   const a=i*2*PI/n,f=p(a,.37),g=p(a+PI/n,-.39);
   this.tri(u,t,f,col,m);this.tri(b,v,g,tint(col,-.32),m);
   this.tri(u,v,f,tint(col,-.06),m);this.tri(f,v,g,tint(col,-.18),m);
   u=f;v=g;
  }
 }
 pack(){const p=this.data.subarray(0,this.n);this.n=0;return p}
}
