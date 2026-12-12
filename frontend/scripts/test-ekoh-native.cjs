const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const file = path.resolve(__dirname,'../modules/ekoh/personal/nativeContracts.ts');
let c;
try {
    const ts = require('typescript');
    const compiled = ts.transpileModule(fs.readFileSync(file,'utf8'),{fileName:file,compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022},reportDiagnostics:true});
    assert.equal(compiled.diagnostics.length,0);
    const m={exports:{}};
    new Function('module','exports',compiled.outputText)(m,m.exports);
    c=m.exports;
} catch (e) { if(e.code !== 'MODULE_NOT_FOUND') throw e; c=require(file); }
const scope={world_id:1,release_id:132};
const raw='{"artifact":{"payload":{"document":{"experiences":{},"value":1.0,"a":"escaped \\" braces } [","n":1e-7}}},"state":{}}';
const preview={native_admission:false, catalogue_resolved:true, revision:1,source_candidate_sha256:'a'.repeat(64)};
const cases=[
 ['raw decimal and exponent preserved',()=>{assert.equal(c.capsuleRaw(raw),raw);assert(c.previewBody(scope,raw,'preview').includes('"value":1.0'));assert(c.admissionBody(scope,raw,preview,0).includes('"n":1e-7'));}],
 ['separate files without normalization',()=>{const art='{"value":1.0}';assert(c.capsuleRaw(art,'{}').includes(art));}],
 ['raw download from server response',()=>{assert.equal(c.rawMember('{"scope":{"capsule":"not the source"},"capsule":'+raw+',"admission":null}','capsule'),raw);}],
 ['scope and revision checks',()=>{assert(c.sameScope(scope,{...scope}));assert(!c.sameScope(scope,{...scope,release_id:133}));assert.throws(()=>c.admissionBody(scope,raw,preview,1));}],
 ['no accepted or unverified preview',()=>{assert.throws(()=>c.admissionBody(scope,raw,{...preview,native_admission:true},0));assert.throws(()=>c.admissionBody(scope,raw,{...preview,catalogue_resolved:false},0));}],
 ['size bound and missing capsule rejected',()=>{assert.throws(()=>c.capsuleRaw('{}'));assert.throws(()=>c.capsuleRaw(' '.repeat(c.MAX_BYTES+1)));}],
 ['duplicate keys preserved for server rejection',()=>{const dup='{"artifact":{"payload":1,"payload":2},"state":{}}';assert(c.previewBody(scope,c.capsuleRaw(dup),'preview').includes('"payload":1,"payload":2'));}],
];
for(const [name,check] of cases){check();console.log('PASS',name);}
console.log(cases.length+'/'+cases.length+' native UI contract tests passed');
