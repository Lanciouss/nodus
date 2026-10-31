const assert = require('node:assert/strict');
const test = require('node:test');
const fs = require('node:fs');
const vm = require('node:vm');
const ts = require('typescript');
const scope = { exports: {}, URL };
vm.runInNewContext(ts.transpileModule(fs.readFileSync('src/data/owner-session.ts', 'utf8'), {compilerOptions: {module: ts.ModuleKind.CommonJS}}).outputText, scope);
const valid = () => ({baseUrl: 'https://controller.example.ts.net:8444',controllerId:'fixture-controller',tokenId:'a'.repeat(16),token:'b'.repeat(43),username:'owner',expiresAt:Date.now()/1000+3600});
test('account credentials reject malformed and credential-bearing origins before storage', () => {
  assert.equal(scope.exports.parseOwnerSession(valid()).username,'owner');
  for(const patch of [{baseUrl:'https://user:password@example.test'},{baseUrl:'https://example.test/?token=bad'},{baseUrl:'http://example.test'},{token:'bad'},{tokenId:'bad'},{expiresAt:'tomorrow'},{username:'<script>'}]) assert.throws(()=>scope.exports.parseOwnerSession({...valid(),...patch}));
});
test('untrusted extra fields are not copied into persisted account credentials',()=>{
  const result=scope.exports.parseOwnerSession({...valid(),password:'not-a-real-password',configuration:{}});
  assert.equal(result.password,undefined); assert.equal(result.configuration,undefined);
});
