import {clamp,cos,sin,rng,type Vec} from './valley-mesh';

// Static relief and its depth are cached together. A rider can pass behind
// a roof without drawing the hills or the roof again.
const vertex=`#version 300 es
layout(location=0) in vec3 p;
layout(location=1) in vec3 paint;
layout(location=2) in float kind;
uniform vec4 view; // cos, sin, x, z
uniform vec4 lens; // ndc scale, pitch
uniform bool shadowPass;
out vec3 world,col;
flat out float mat;
void main(){
 world=p; col=paint; mat=kind;
 vec2 r=p.xz-view.zw;
 float d=dot(r,view.yx);
 gl_Position=shadowPass?vec4((p.xz+vec2(.84,-.5)*p.y)/20.,-p.y/12.,1.):
 vec4(dot(r,vec2(view.x,-view.y))*lens.x,(p.y*lens.w-d*lens.z)*lens.y,-(p.y*lens.z+d*lens.w)/60.,1.);
}`;
const fragment=`#version 300 es
precision highp float;
in vec3 world,col;
flat in float mat;
uniform highp sampler2DShadow shade;
uniform sampler2D grain;
uniform vec2 mood;
out vec4 outColor;
float noiseAt(vec2 uv){return texture(grain,uv/256.).r-.5;}
void main(){
 vec2 uv=world.xz+vec2(world.y*.61,world.y*1.23);
 vec2 sc=(world.xz+vec2(.84,-.5)*world.y)/40.+.5;
 float sun=texture(shade,vec3(sc,.5-world.y/24.-.0014));
 float fleck=noiseAt(uv*109.)*.12+noiseAt(uv*22.)*.12+noiseAt(uv*4.)*.09;
 vec3 c=col*(1.+fleck);
 if(mat==3.){
  float n=noiseAt(uv*2.)+.5*noiseAt(uv*7.);
  c*=1.+.42*n+.15*noiseAt(uv*54.);
  c+=n*vec3(.078,.02,-.05);
 }
 if(mat==1.){
  vec2 w=world.xz*vec2(4.,38.);
  float n=noiseAt(w+vec2(mood.y*.8,-mood.y*4.))+.55*noiseAt(w*.4-vec2(0.,mood.y*1.7));
  c=col+vec3(.054,.13,.14)*n+smoothstep(.42,.64,n)*vec3(.93,.88,.61);
 }
 c*=mix(vec3(.48,.57,.72),vec3(1.09,1.015,.91),sun);
 c*=mix(vec3(1.),vec3(.92,.63,.61)+vec3(.2,.07,-.04)*sun,mood.x);
 c+=vec3(.024,.03,.075)*mood.x;
 if(mat==2.)c=col*1.35;
 float haze=smoothstep(11.,25.,length(world.xz*vec2(1.,.92)));
 outColor=vec4(mix(c,vec3(.63,.67,.67),haze*.68),1.);
}`;
export class Lens {
 x=0;z=0;angle=.13;zoom=1;w=1;h=1;
 pitch=.849;
 get scale(){return Math.min(this.w/25,this.h/16.8)*this.zoom}
 xy([x,y,z]:Vec){
  const co=cos(this.angle),si=sin(this.angle),s=this.scale;
  return [this.w/2+s*((x-this.x)*co-(z-this.z)*si),
   this.h/2+s*(((x-this.x)*si+(z-this.z)*co)*sin(this.pitch)-y*cos(this.pitch))];
 }
 drag(dx:number,dy:number){
  const v=dy/sin(this.pitch),a=this.angle;
  this.x=clamp(this.x-(dx*cos(a)+v*sin(a))/this.scale,-10,10);
  this.z=clamp(this.z+(dx*sin(a)-v*cos(a))/this.scale,-9,9);
 }
}
export function gpu(canvas:HTMLCanvasElement,land:Float32Array){
 const gl=canvas.getContext('webgl2',{alpha:false,stencil:true,antialias:false,preserveDrawingBuffer:false});
 if(!gl)return;
 const g=gl,pr=g.createProgram()!;
 function attach(kind:number,src:string){
  const sh=g.createShader(kind)!;g.shaderSource(sh,src);g.compileShader(sh);
  if(!g.getShaderParameter(sh,g.COMPILE_STATUS))throw Error(g.getShaderInfoLog(sh)||'shader');
  g.attachShader(pr,sh);g.deleteShader(sh);
 }
 attach(g.VERTEX_SHADER,vertex);attach(g.FRAGMENT_SHADER,fragment);
 g.linkProgram(pr);if(!g.getProgramParameter(pr,g.LINK_STATUS))throw Error(g.getProgramInfoLog(pr)||'link');
 g.useProgram(pr);g.enable(g.DEPTH_TEST);
 const u=(name:string)=>g.getUniformLocation(pr,name),view=u('view'),lens=u('lens'),shadowPass=u('shadowPass'),mood=u('mood');
 const fixed=g.createBuffer(),live=g.createBuffer();
 function bind(b:WebGLBuffer|null){
  g.bindBuffer(g.ARRAY_BUFFER,b);
  for(let i=0;i<3;i++){g.enableVertexAttribArray(i);g.vertexAttribPointer(i,i===2?1:3,g.FLOAT,false,28,i*12)}
 }
 bind(fixed);g.bufferData(g.ARRAY_BUFFER,land,g.STATIC_DRAW);
 const count=land.length/7;
 const random=rng(311),grain=g.createTexture();
 g.activeTexture(g.TEXTURE1);g.bindTexture(g.TEXTURE_2D,grain);
 g.texImage2D(g.TEXTURE_2D,0,g.R8,256,256,0,g.RED,g.UNSIGNED_BYTE,Uint8Array.from({length:65536},()=>random()*256));
 g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.LINEAR);
 g.uniform1i(u('grain'),1);g.uniform1i(u('shade'),0);
 const sun=g.createFramebuffer(),depth=g.createTexture(),back=g.createFramebuffer(),rgb=g.createRenderbuffer(),z=g.createRenderbuffer();
 g.activeTexture(g.TEXTURE0);g.bindTexture(g.TEXTURE_2D,depth);
 const res=2048;
 g.texImage2D(g.TEXTURE_2D,0,g.DEPTH_COMPONENT24,res,res,0,g.DEPTH_COMPONENT,g.UNSIGNED_INT,null);
 for(const [k,v] of [[g.TEXTURE_MIN_FILTER,g.LINEAR],[g.TEXTURE_MAG_FILTER,g.LINEAR],[g.TEXTURE_COMPARE_MODE,g.COMPARE_REF_TO_TEXTURE],[g.TEXTURE_WRAP_S,g.CLAMP_TO_EDGE],[g.TEXTURE_WRAP_T,g.CLAMP_TO_EDGE]])g.texParameteri(g.TEXTURE_2D,k,v);
 g.bindFramebuffer(g.FRAMEBUFFER,sun);
 g.framebufferTexture2D(g.FRAMEBUFFER,g.DEPTH_ATTACHMENT,g.TEXTURE_2D,depth,0);
 g.drawBuffers([g.NONE]);g.readBuffer(g.NONE);
 // No sampler in the depth-only pass (no texture feedback).
 g.bindTexture(g.TEXTURE_2D,null);g.viewport(0,0,res,res);
 g.clear(g.DEPTH_BUFFER_BIT);g.uniform1i(shadowPass,1);g.drawArrays(g.TRIANGLES,0,count);
 g.uniform1i(shadowPass,0);g.bindTexture(g.TEXTURE_2D,depth);
 g.clearColor(.47,.54,.56,1);
 let w=0,h=0;
 return {
  paint(cam:Lens,evening:number,time:number,update:boolean,moving:Float32Array[]){
   const pixel=Math.min(devicePixelRatio*1.28,1.8,Math.sqrt(2350000/(cam.w*cam.h)));
   const x=Math.round(cam.w*pixel),y=Math.round(cam.h*pixel);
   if(x<1||y<1)return;
   g.bindFramebuffer(g.FRAMEBUFFER,back);
   if(w!==x||h!==y){
    canvas.width=w=x;canvas.height=h=y;g.viewport(0,0,w,h);
    function target(r:WebGLRenderbuffer|null,format:number,at:number){
     g.bindRenderbuffer(g.RENDERBUFFER,r);g.renderbufferStorage(g.RENDERBUFFER,format,w,h);
     g.framebufferRenderbuffer(g.FRAMEBUFFER,at,g.RENDERBUFFER,r);
    }
    target(rgb,g.RGBA8,g.COLOR_ATTACHMENT0);target(z,g.DEPTH24_STENCIL8,g.DEPTH_STENCIL_ATTACHMENT);update=true;
   }
   g.uniform2f(mood,evening,time);
   if(update){
    g.uniform4f(view,cos(cam.angle),sin(cam.angle),cam.x,cam.z);
    g.uniform4f(lens,2*cam.scale/cam.w,2*cam.scale/cam.h,sin(cam.pitch),cos(cam.pitch));
    g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);bind(fixed);g.drawArrays(g.TRIANGLES,0,count);
   }
   // Explicitly initialise the composited buffer. Some implementations
   // lazily clear it at the first draw after a framebuffer copy.
   g.bindFramebuffer(g.FRAMEBUFFER,null);
   g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);
   g.bindFramebuffer(g.READ_FRAMEBUFFER,back);
   g.blitFramebuffer(0,0,w,h,0,0,w,h,g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT,g.NEAREST);
   g.bindFramebuffer(g.FRAMEBUFFER,null);bind(live);for(const data of moving){g.bufferData(g.ARRAY_BUFFER,data,g.STREAM_DRAW);
    g.drawArrays(g.TRIANGLES,0,data.length/7);
   }
  },
  free(){
   g.deleteProgram(pr);[fixed,live].forEach(b=>g.deleteBuffer(b));
   [depth,grain].forEach(b=>g.deleteTexture(b));[rgb,z].forEach(b=>g.deleteRenderbuffer(b));
   [sun,back].forEach(b=>g.deleteFramebuffer(b));
  }
 };
}
