const assert=require('node:assert/strict'); const test=require('node:test'); const fs=require('node:fs'); const vm=require('node:vm'); const ts=require('typescript');
function harness(){
  let themeName='obsidian', preferences={contrast:'low',reduceMotion:false,fluidBackground:true},slot, effect, lastDeps;
  const calls=[];
  const owner={session:{tokenId:'one'},document:{workspace:{presentation:{themeName,...preferences}}},syncing:false,savePresentation: value=>{calls.push(value);owner.syncing=true;return Promise.resolve();}};
  const setThemeName=value=>{themeName=value;},update=value=>{preferences={...preferences,...value};};
  const ctx={exports:{},require:name=>({react:{useRef:()=>slot??=( {current:null}),useEffect:(fn,deps)=>{if(!lastDeps||deps.some((v,i)=>v!==lastDeps[i])){effect=fn;lastDeps=deps;}}},'@/data/owner-context':{useOwnerAccount:()=>owner},'@/theme/theme-context':{usePowerTheme:()=>({themeName,themeReady:true,setThemeName})},'@/theme/ui-preferences':{useUIPreferences:()=>({preferences,update})}})[name]};
  vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/components/settings/account-presentation-bridge.tsx','utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText,ctx);
  const render=()=>{effect=null;ctx.exports.AccountPresentationBridge();effect?.();};
  const ack=value=>{owner.document={workspace:{presentation:value}};owner.syncing=false;};
  return {owner,calls,render,ack,setThemeName,theme:()=>themeName};
}
test('rapid theme choices survive an older save acknowledgement',()=>{
  const h=harness();h.render();h.setThemeName('midnight');h.render();assert.equal(h.calls[0].themeName,'midnight');
  h.setThemeName('aurora');h.render();assert.equal(h.calls.length,1);
  h.ack(h.calls[0]);h.render();assert.equal(h.theme(),'aurora');assert.equal(h.calls[1].themeName,'aurora');
  h.ack(h.calls[1]);h.render();assert.equal(h.theme(),'aurora');assert.equal(h.calls.length,2);
});
test('appearance selected on another client applies without echoing a new save',()=>{
  const h=harness();h.render();h.ack({...h.owner.document.workspace.presentation,themeName:'ember'});h.render();h.render();
  assert.equal(h.theme(),'ember');assert.equal(h.calls.length,0);
});

test('server JSON key ordering does not create a presentation save loop',()=>{
  const h=harness();h.render();
  h.ack({contrast:'low',fluidBackground:true,reduceMotion:false,themeName:'obsidian'});
  h.render();h.render();
  assert.equal(h.calls.length,0);
});
