// SPDX-License-Identifier: GPL-2.0-or-later
// Draws the desktop backgrounds, 3840 x 2160, our own designs: node dock/tools/wallpapers.mjs [names...]  (Chrome, Node 22+)
// Every one has other colours along its lower edge (LOW), where the glass dock stands.
import { spawn } from "node:child_process"; import fs from "node:fs"; import path from "node:path"; import os from "node:os";
const HEAD = `#version 300 es
precision highp float; out vec4 o; uniform vec2 size;
float h1(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
vec2 h2(vec2 p){ return vec2(h1(p),h1(p+17.3)); }
float n(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*f*(f*(f*6.-15.)+10.);
  return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+1.),f.x),f.y); }
float fbm(vec2 p,int k){ float a=.5,s=0.; for(int i=0;i<k;i++){ s+=a*n(p); p=mat2(1.6,1.2,-1.2,1.6)*p+3.1; a*=.5; } return s; }
vec3 hex(int c){ return pow(vec3((c>>16)&255,(c>>8)&255,c&255)/255.,vec3(2.2)); }
vec3 ramp(float t,vec3 a,vec3 b,vec3 c,vec3 d){ t=clamp(t,0.,1.)*3.; return t<1.?mix(a,b,smoothstep(0.,1.,t)):t<2.?mix(b,c,smoothstep(0.,1.,
  t-1.)):mix(c,d,smoothstep(0.,1.,t-2.)); }
float px;`;
const TAIL = `
void main(){ px=1./size.y; vec2 uv=gl_FragCoord.xy/size, p=(gl_FragCoord.xy-.5*size)/size.y; vec3 c=scene(p,uv);
  float w=uv.x*2.99+.35*sin(uv.x*9.)+.6*fbm(p*3.,3)-.3; vec3 l=ramp(w/3.,LOW);
  c=mix(c,l*(.55+1.1*dot(c,vec3(.3,.5,.2))),.82*smoothstep(.27,.02,uv.y+.05*sin(uv.x*7.+1.)));
  c*=1.-.28*dot(p,p); c=pow(clamp(c,0.,1.),vec3(1./2.2)); o=vec4(c+(h1(gl_FragCoord.xy)+h1(gl_FragCoord.yx+9.)-1.)/255.,1.); }`;
const ART = {
  silk: ["hex(0xff8a5c),hex(0xffc46b),hex(0x36d6c3),hex(0x2f7bff)", `vec3 scene(vec2 p,vec2 uv){
    vec2 q=mat2(.82,.57,-.57,.82)*p; float f=q.y*2.1+.42*sin(q.x*2.1+1.)+.2*sin(q.x*4.7+q.y*3.)+.5*fbm(q*.9,3);
    float s=0.; for(int i=1;i<5;i++){ float k=float(i); s+=sin(f*k*4.1+1.4*sin(q.x*1.7+k))/k; }
    float e=dFdy(s)*size.y*.035; vec3 c=ramp(.5+.28*s+.2*uv.x,hex(0x16063b),hex(0x5b1fb8),hex(0xe0409a),hex(0xffb08a)); return c*(.75+.5*clamp(e,-1.,
      1.2))+.05*max(e,0.); }`],
  dunes: ["hex(0x0fb5ae),hex(0x1c7ed6),hex(0x7048e8),hex(0xf06595)", `vec3 scene(vec2 p,vec2 uv){
    vec3 c=ramp(uv.y,hex(0xff9a62),hex(0xff7e6b),hex(0xa24b9c),hex(0x2a2360)); vec2 s=p-vec2(.42,.17); float d=length(s);
    c+=hex(0xffd9a0)*.55*exp(-d*3.6); c=mix(c,hex(0xfff0cf),smoothstep(.092,.0905,d));
    for(int i=0;i<6;i++){ float k=float(i); float x=p.x*(.55+.13*k)+k*3.7; float r=.1-.085*k+.12*sin(x*2.1)+.05*sin(x*4.6+k)+.02*n(vec2(x*5.,k));
      float slope=cos(x*2.1)*.7+cos(x*4.6+k)*.4; vec3 a=ramp(k/5.,hex(0xf0805f),hex(0xc8455f),hex(0x7b2a6b),hex(0x2a1650)); float dy=r-p.y;
      float rip=.05*sin((p.y*130.+p.x*22.+7.*fbm(p*5.+k,3)))*smoothstep(0.,.08,dy);
      a*=.72+.42*smoothstep(-.7,.7,slope)+rip; a+=.16*hex(0xffc08a)*exp(-dy*26.); c=mix(c,a,smoothstep(-px,px,dy)); } return c; }`],
  ribbons: ["hex(0xffd166),hex(0xef476f),hex(0x9b5de5),hex(0x00bbf9)",
    `vec3 scene(vec2 p,vec2 uv){ vec3 c=ramp(uv.y,hex(0x041226),hex(0x06264a),hex(0x0a3f6e),hex(0x0c1c46));
    for(int i=0;i<9;i++){ float k=float(i); float y=-.5+k*.13+.17*sin(p.x*1.9+k*.62)+.05*sin(p.x*4.3-k*.9); float w=.095+.035*sin(p.x*1.3+k);
      float d=(p.y-y)/w;
      if(d>0.&&d<1.){ vec3 a=ramp(abs(fract(.5*(k*.137+.28*uv.x+.1))*2.-1.),hex(0x00c2ff),hex(0x3a5bff),hex(0xa53bff),hex(0x21e6b4));
        float g=pow(1.-d,2.2); c=mix(c,a*(.25+.95*g),.72); c+=.5*exp(-d*w*400.)+.12*exp(-(1.-d)*w*260.); }
      c*=1.-.35*smoothstep(.05,0.,y-p.y)*step(p.y,y); } return c; }`],
  marble: ["hex(0xff5d8f),hex(0xff9f1c),hex(0xffe066),hex(0x4cc9f0)",
    `vec3 scene(vec2 p,vec2 uv){ vec2 q=p*1.35+4.; vec2 a=vec2(fbm(q,6),fbm(q+vec2(5.2,1.3),6)); vec2 b=vec2(fbm(q+3.6*a+vec2(1.7,9.2),6),
      fbm(q+3.6*a+vec2(8.3,2.8),6));
    float f=fbm(q+3.8*b,7); vec3 c=ramp(f*1.65-.33,hex(0x021b1f),hex(0x04636b),hex(0x2ec4b6),hex(0xf2efe2)); c=mix(c,hex(0x0a2a5e),.65*smoothstep(.45,
      .75,a.y)); c=mix(c,hex(0xe8b04a),.9*smoothstep(.03,.0,abs(f-.52))*smoothstep(.4,.62,b.x));
    float e=dFdx(f)*size.y*.16; return c*(1.+clamp(e,-.45,.6)); }`],
  nebula: ["hex(0x12c2a9),hex(0x2d8cff),hex(0xb14cff),hex(0xff7a59)",
    `vec3 scene(vec2 p,vec2 uv){ vec2 q=p*1.5+vec2(7.,2.); float w=fbm(q*1.1,6); float f=fbm(q+2.4*vec2(w,fbm(q+4.,6)),8),g=fbm(q*1.7+1.8*w+9.,8);
    vec3 c=hex(0x05050f); c+=hex(0x5a2bd8)*1.5*pow(smoothstep(.32,.8,f),1.6); c+=hex(0xff4f8b)*1.35*pow(smoothstep(.45,.85,g),1.7);
      c+=hex(0x1ec8ff)*.9*pow(smoothstep(.5,.8,f*g*2.1),2.); c*=.35+1.25*smoothstep(.25,.62,fbm(q*2.6+f,7));
    for(int k=0;k<3;k++){ float z=70.*pow(2.1,float(k)); vec2 s=p*z,i=floor(s),r=h2(i+float(k)*31.); float d=length(fract(s)-.2-.6*r)/z*size.y;
      float m=step(.9,h1(i+3.3))*pow(h1(i+7.7),7.); c+=m*(1.3*exp(-d*d*.09)+.12*exp(-d*.13))*mix(vec3(1.,.75,.6),vec3(.65,.8,1.),r.x); } return c; }`],
  peaks: ["hex(0xff6b6b),hex(0xffb86b),hex(0x5ad1a5),hex(0x3aa0ff)",
    `vec3 scene(vec2 p,vec2 uv){ vec3 c=ramp(uv.y*1.1,hex(0xffd6c2),hex(0xffb3b8),hex(0x8f8fe8),hex(0x2b3fa8)); c=mix(c,hex(0xfff3dc),
      .85*exp(-length(p-vec2(.38,.2))*4.5));
    for(int i=0;i<7;i++){ float k=float(i); float x=p.x*(1.+.22*k)+k*5.3; float r=0.,a=.27,f=1.25; for(int j=0;j<7;j++){ r+=a*(1.-abs(2.*n(vec2(x*f,
      k*7.+float(j)))-1.)); a*=.36; f*=2.05; } r=r*.85-.13-.095*k; float d=r-p.y;
      vec3 a3=ramp(k/6.,hex(0x7fc0dc),hex(0x3f86b8),hex(0x1c4a80),hex(0x071a3a)); a3=mix(a3,ramp(k/6.,hex(0xc6ecf2),hex(0x8ccbe0),hex(0x4b8fbf),
        hex(0x2a5c92)),.75*smoothstep(.0,.32,d)*(.7+.5*fbm(p*4.+k,4))); c=mix(c,a3,smoothstep(-px,px,d)); } return c; }`],
  neon: ["hex(0xffe14d),hex(0xff8c42),hex(0x29ffc6),hex(0x3d7bff)",
    `vec3 scene(vec2 p,vec2 uv){ float H=-.06; vec3 c=ramp((uv.y-.42)*1.6,hex(0xff4fa3),hex(0x9a2bd0),hex(0x35127a),hex(0x0c0630)); vec2 s=p-vec2(0.,
      .13); float d=length(s);
      vec3 sun=ramp((s.y+.24)*2.1,hex(0xff2d8a),hex(0xff6a5e),hex(0xffc24a),hex(0xfff0a0)); float gap=s.y<.06?smoothstep(-.012,.012,
        sin(s.y*110.)-mix(-1.1,.9,(.06-s.y)*3.6)*1.):1.; c+=hex(0xff5a9e)*.6*exp(-max(d-.24,0.)*7.); c=mix(c,sun,smoothstep(.241,.2395,d)*gap);
      vec2 g=p*90.,i=floor(g); float st=pow(h1(i),40.)*exp(-pow(length(fract(g)-.5)*7.,2.)); c+=st*smoothstep(.1,.4,p.y);
      for(int k=0;k<2;k++){ float q=float(k); float r=H+.015+(.13-.05*q)*pow(abs(p.x)*1.1,1.2)*(.5+1.2*n(vec2(p.x*(7.+6.*q)+q*9.,q))); float m=r-p.y;
        c=mix(c,mix(hex(0x2a0d5c),hex(0x12052f),q),smoothstep(-px,px,m)); c+=hex(0x39e6ff)*.6*exp(-abs(m)*size.y*.35); }
      if(p.y<H){ float z=.16/(H-p.y); float x=p.x*z*3.2; vec3 f=mix(hex(0x1a0640),hex(0x4a1080),exp(-(H-p.y)*7.)); float wx=fwidth(x),wz=fwidth(z*3.);
        float lx=abs(fract(x)-.5)/wx, lz=abs(fract(z*3.)-.5)/wz; float l=exp(-pow(max(lx-.6,0.),1.)*.55)+exp(-max(lz-.6,0.)*.55);
        f+=hex(0x2ff3ff)*l*.8*smoothstep(0.,.05,H-p.y)+hex(0xff4fa3)*.5*exp(-(H-p.y)*22.); c=f; } return c; }`],
  contours: ["hex(0xff7b54),hex(0xffb26b),hex(0xffd56f),hex(0x4fd1a1)",
    `vec3 scene(vec2 p,vec2 uv){ float f=fbm(p*1.25+vec2(2.,6.),4)*13.; float i=floor(f),t=fract(f); vec3 a=ramp((i-2.)/8.,hex(0x0a2540),
      hex(0x125b7a),hex(0x2a9d8f),hex(0xe9f5db)); float g=length(vec2(dFdx(f),dFdy(f)))+1e-5;
      a*=.93+.1*n(p*3.+i); float sh=exp(-t/g/size.y*70.)*.0+.42*exp(-(1.-t)/g*.028); a*=1.-sh; a+=.16*exp(-t/g*.35); return a; }`],
  planet: ["hex(0x27e0b3),hex(0x2f9bff),hex(0x9a5bff),hex(0xff6fae)",
    `vec3 scene(vec2 p,vec2 uv){ vec2 s=p-vec2(.25,-1.42); float R=1.5,d=length(s)-R; vec3 c=hex(0x03040c)+hex(0x1a1f55)*.35*fbm(p*2.+3.,6);
      for(int k=0;k<3;k++){ float z=60.*pow(2.,float(k)); vec2 q=p*z,i=floor(q); float e=length(fract(q)-.2-.6*h2(i))/z*size.y; c+=step(.88,
      h1(i+float(k)+.5))*pow(h1(i+4.4),6.)*exp(-e*e*.1); }
      float a=atan(s.x,s.y); float L=.35+.9*exp(-pow((a+.22)*2.3,2.)); if(d>0.){
        c+=hex(0x3fa2ff)*1.5*L*exp(-d*24.)+hex(0xffb27a)*1.2*L*exp(-d*85.)*smoothstep(.0,.004,d+.003); }
      else { float z=sqrt(max(R*R-dot(s,s),0.)); vec2 m=vec2(asin(clamp(s.x/R,-1.,1.)),z)*vec2(2.2,3.); float l=fbm(m*2.+5.,8),cl=fbm(m*3.4+2.*l,8);
        vec3 g=mix(hex(0x06295e),hex(0x2c7a5a),smoothstep(.5,.56,l)); g=mix(g,vec3(.95),.85*smoothstep(.47,.72,cl)); c=g*(.1+1.05*L*smoothstep(1.3,.1,
        z))+hex(0x55b4ff)*1.1*L*exp(d*16.); }
      vec2 u=p-vec2(-.55,.29); float e=length(u); float M=smoothstep(.0705,.0695,e); vec3 mo=hex(0xd9cfc4)*(.45+.75*fbm(u*32.+3.,6))*smoothstep(-.06,
        .07,dot(u,vec2(.75,-.62))); c=mix(c,mo,M); return c; }`],
  bokeh: ["hex(0x3ddc97),hex(0x46b1ff),hex(0xb388ff),hex(0xffd447)",
    `vec3 scene(vec2 p,vec2 uv){ vec3 c=ramp(uv.x*.7+uv.y*.45,hex(0x2a0a24),hex(0x5e1235),hex(0x8c2f2a),hex(0x2b0f3a)); for(int k=0;k<5;k++){
      float z=2.6+1.3*float(k); vec2 q=p*z+float(k)*7.1,i=floor(q); for(int y=-1;y<2;y++)for(int x=-1;x<2;x++){ vec2 j=i+vec2(x,y),
      r=h2(j+float(k)*13.); float R=(.24+.3*r.y); float d=length(q-j-r); float on=step(.42,h1(j+5.5));
      float m=smoothstep(R,R-(.012+.05*fract(r.x*7.))*(1.+.4*float(4-k)),d); vec3 a=ramp(fract(r.x*3.7+r.y),hex(0xffb347),hex(0xff5e7e),hex(0xffe3a3),
        hex(0xff7a3d)); c+=a*on*m*(.07+.17*pow(d/R,5.))*(1.1-.12*float(k)); } } return c; }`],
  facets: ["hex(0xff9f43),hex(0xff5e8a),hex(0x8f6bff),hex(0x33d6ff)",
    `vec2 pt(vec2 i){ return i+.76*(h2(i)-.5); } float side(vec2 a,vec2 b,vec2 q){ b-=a; q-=a; return b.x*q.y-b.y*q.x; }
    vec3 scene(vec2 p,vec2 uv){ vec2 q=p*6.5+20.,c0=floor(q); vec2 A,B,C; float best=0.; for(int y=-1;y<2;y++)for(int x=-1;x<2;x++){ vec2 i=c0+vec2(x,
      y); vec2 a=pt(i),b=pt(i+vec2(1,0)),c=pt(i+vec2(1,1)),d=pt(i+vec2(0,1));
      if(side(a,b,q)>=0.&&side(b,c,q)>=0.&&side(c,a,q)>=0.){A=a;B=b;C=c;best=1.;} if(side(a,c,q)>=0.&&side(c,d,q)>=0.&&side(d,a,q)>=0.){A=a;B=c;C=d;
        best=1.;} }
      vec2 m=(A+B+C)/3.; vec3 N=normalize(cross(vec3(B-A,2.4*(fbm(B*.45,3)-fbm(A*.45,3))+.5*(h1(B)-h1(A))),vec3(C-A,2.4*(fbm(C*.45,3)-fbm(A*.45,
        3))+.5*(h1(C)-h1(A))))); float l=clamp(dot(N,normalize(vec3(-.5,.65,.75))),0.,1.);
      vec2 g=(m-20.)/6.5; vec3 c=ramp(.5+.42*g.x+.55*g.y,hex(0x0b1a4a),hex(0x1f4fd8),hex(0x18b6c9),hex(0xb6ffd9)); c*=.35+1.05*l*l; c+=.22*pow(l,14.);
        float e=min(min(side(A,B,q)/length(B-A),side(B,C,q)/length(C-B)),side(C,A,q)/length(A-C)); return c+.1*exp(-e*70.); }`],
  shore: ["hex(0xff6f91),hex(0xff9671),hex(0xffc75f),hex(0xf9f871)",
    `vec3 scene(vec2 p,vec2 uv){ float s=p.y*1.0-p.x*.32+.02; float w=.09*sin(p.x*3.1+.6)+.05*sin(p.x*6.7)+.12*(fbm(p*3.,5)-.5); float d=s-w;
      vec3 sea=ramp(d*1.9,hex(0x8ff0e0),hex(0x25c4c9),hex(0x0b7fb0),hex(0x06386e)); float ca=0.; vec2 q=p*9.; for(int i=0;i<4;i++){
      q+=vec2(sin(q.y*1.3+float(i)),cos(q.x*1.2-float(i)))*.62; ca+=1./(abs(sin(q.x+q.y))*9.+.7); } sea+=.055*pow(ca,1.5)*exp(-max(d,0.)*2.4)*hex(0xd8fff6);
      vec3 sand=hex(0xf0cfa0)*(.9+.12*fbm(p*7.,5)+.07*(h1(floor(p*size.y/2.))-.5)); sand=mix(sand,hex(0xb98a5c),.75*smoothstep(-.13,-.0,d));
        vec3 c=mix(sand,sea,smoothstep(-.004,.03,d)); for(int k=0;k<4;k++){ float z=float(k); float o=d-z*.135-.035*(fbm(p*5.+z*9.,
        5)-.5)-.02*sin(p.x*5.+z*2.); float l=fbm(p*34.+z*5.,6); float th=.05-.007*z; float fo=smoothstep(th,0.,abs(o-.008))*smoothstep(.36+.045*z,.6,
        l+.32*exp(-abs(o)*70.)); c=mix(c,vec3(.96,.99,1.),fo*(.95-.14*z)); c*=1.-.12*smoothstep(.02,0.,abs(o+.025)); } return c; }`],
};
const names = process.argv.slice(2).length ? process.argv.slice(2) : Object.keys(ART), out = path.join(import.meta.dirname, "../wallpaper");
const chrome = process.env.CHROME || "C:/Program Files/Google/Chrome/Application/chrome.exe", wait = (ms) => new Promise((r) => setTimeout(r, ms)),
  port = 9300 + (process.pid % 600);
const c = spawn(chrome, ["--headless=new", "--remote-debugging-port=" + port, "--user-data-dir=" + fs.mkdtempSync(path.join(os.tmpdir(), "wall-")),
  "--ignore-gpu-blocklist", "about:blank"], { stdio: "ignore" });
setTimeout(() => { console.log("took over 55 s"); c.kill(); process.exit(1); }, 55000).unref();
let t; for (let i = 0; i < 60 && !t; i++) { try { t = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((x) => x.type === "page");
  } catch { await wait(150); } }
const ws = new WebSocket(t.webSocketDebuggerUrl), wants = {}; let id = 0; await new Promise((r) => (ws.onopen = r));
ws.onmessage = (e) => { const m = JSON.parse(e.data); wants[m.id]?.(m.result); };
const ev = (x) => new Promise((r) => { wants[++id] = r; ws.send(JSON.stringify({ id, method: "Runtime.evaluate", params: { expression: x,
  returnByValue: true, awaitPromise: true } })); });
await ev(`window.draw = async (fs) => { const v = document.createElement("canvas"); v.width = 3840; v.height = 2160; const g = v.getContext("webgl2",
  { preserveDrawingBuffer: true }), p = g.createProgram();
  for (const [k, s] of [[g.VERTEX_SHADER, "#version 300 es\\nvoid main(){ gl_Position=vec4(vec2(gl_VertexID%2,gl_VertexID/2)*4.-1.,0,1); }"],
    [g.FRAGMENT_SHADER, fs]]) { const h = g.createShader(k); g.shaderSource(h, s); g.compileShader(h); if (!g.getShaderParameter(h,
    g.COMPILE_STATUS)) return "ERROR " + g.getShaderInfoLog(h); g.attachShader(p, h); }
  g.linkProgram(p); g.useProgram(p); g.viewport(0, 0, 3840, 2160); g.uniform2f(g.getUniformLocation(p, "size"), 3840, 2160); g.enable(g.SCISSOR_TEST);
    for (let y = 0; y < 2160; y += 120) { g.scissor(0, y, 3840, 120); g.drawArrays(g.TRIANGLES, 0, 3); g.finish(); }
  const b = await new Promise((r) => v.toBlob(r, "image/jpeg", .9)); g.getExtension("WEBGL_lose_context").loseContext(); return new Promise((r) => {
    const f = new FileReader(); f.onload = () => r(f.result.split(",")[1]); f.readAsDataURL(b); }); }; 1`);
for (const name of names) {
  const [low, art] = ART[name], r = await ev(`draw(${JSON.stringify(HEAD + art + TAIL.replace("LOW", low))})`),
    v = r?.result?.value || "ERROR " + JSON.stringify(r).slice(0, 300);
  if (v.startsWith("ERROR")) { console.log(name, v); continue; }
  fs.writeFileSync(path.join(out, name + ".jpg"), Buffer.from(v, "base64")); console.log(name, Math.round(v.length * .75 / 1024), "KB");
}
ws.send(JSON.stringify({ id: ++id, method: "Browser.close" })); await wait(300); c.kill(); process.exit(0);
