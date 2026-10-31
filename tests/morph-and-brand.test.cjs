const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');
function load(path, require, rest={}) {
  const scope={exports:{},require,...rest};
  vm.runInNewContext(ts.transpileModule(fs.readFileSync(path,'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX}}).outputText,scope);
  return scope.exports;
}
const jsx=(type,props)=>({type,props});
test('OS marks retain their brand ink when themes and caller colors change',()=>{
  const colors=load('src/components/power/os-brand-colors.ts',()=>({}));
  const os=load('src/domain/operating-system.ts',()=>({}));
  let theme={accent:'#00ffff'};
  const api=load('src/components/power/os-logo.tsx',name=>({
    'react-native-svg':{default:'Svg',Path:'Path',Rect:'Rect'},'react-native':{Platform:{OS:'web'}},'@/theme/theme-context':{usePowerTheme:()=>({theme})},
    './os-brand-paths':{osBrandPaths:{apple:'apple',windows11:'windows'}},'@/domain/operating-system':os,'./os-brand-colors':colors,'react/jsx-runtime':{jsx,jsxs:jsx},
  })[name]);
  for(const accent of ['#70D6DC','#ADA7DF','#D1D7D9','#D9AB79','#88CFB6']) {
    theme={accent};
    for(const [osId,ink] of [['arch','#1793D1'],['debian','#A80030'],['ios','#F5F5F7'],['windows','#0078D4']]) assert.equal(api.OsLogo({osId,color:accent}).props.children.props.fill,ink);
  }
});
function morphHarness({reduce=false}={}) {
  const emitted=[],effects=[];
  const document={documentElement:{dataset:{}},getElementById:()=>({getBoundingClientRect:()=>({x:16,y:70,width:358,height:680})})};
  const window={innerWidth:390,innerHeight:844,location:{pathname:'/'},matchMedia:()=>({matches:reduce})};
  const api=load('src/components/power/morphing-page-transition.web.tsx',name=>({
    react:{useState:()=>[null,value=>{if(value?.origin)emitted.push(value);}],useEffect:fn=>effects.push(fn),useLayoutEffect:()=>{}},
    'react-dom':{createPortal:()=>null},'react/jsx-runtime':{jsx,jsxs:jsx},'@/theme/theme-context':{usePowerTheme:()=>({theme:{surface:'#000',text:'#fff'}})},
  })[name]??{}, {window,document, getComputedStyle:()=>({borderRadius:'16px'})});
  api.MorphingPageTransitionHost(); effects.forEach(fn=>fn());
  const arm=()=>api.MorphingPageTransition({children:null}).props.onClickCapture({button:0,target:{closest:()=>({getAttribute:()=>null,textContent:'Controls',getBoundingClientRect:()=>({x:24,y:650,width:160,height:48})})}});
  return {api,arm,emitted,window,document};
}
test('a valid button morph navigates immediately and Back reverses the same origin',()=>{
  const h=morphHarness();h.arm(); let calls=0;
  h.api.runMorphNavigation(()=>{calls++;h.window.location.pathname='/devices/detail';},false,'/devices/detail');
  assert.equal(calls,1);assert.equal(h.emitted.length,1);assert.equal(h.emitted[0].reverse,false);
  h.api.runMorphNavigation(()=>{calls++;},true);
  assert.equal(calls,2);assert.equal(h.emitted[1].reverse,true);
});
test('reduced motion, direct links and resized return paths never wait for decoration',()=>{
  const h=morphHarness({reduce:true});h.arm();let calls=0;h.api.runMorphNavigation(()=>calls++,false,'/account');assert.equal(calls,1);assert.equal(h.emitted.length,0);
  const ordinary=morphHarness();ordinary.api.runMorphNavigation(()=>calls++);assert.equal(ordinary.emitted.length,0);
  ordinary.arm();ordinary.api.runMorphNavigation(()=>{ordinary.window.location.pathname='/account';},false,'/account');ordinary.window.innerWidth=800;ordinary.api.runMorphNavigation(()=>calls++,true);assert.equal(ordinary.emitted.length,1);assert.equal(calls,3);
});
