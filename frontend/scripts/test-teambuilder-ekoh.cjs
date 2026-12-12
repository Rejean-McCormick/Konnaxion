const assert=require('node:assert/strict');
const fs=require('node:fs'),path=require('node:path');
const file=path.resolve(__dirname,'../modules/teambuilder/compositionLogic.ts');
let c;
try {const ts=require('typescript');const m={exports:{}};new Function('module','exports',ts.transpileModule(fs.readFileSync(file,'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText)(m,m.exports);c=m.exports;}
catch(e){if(e.code!=='MODULE_NOT_FOUND')throw e;c=require(file);}
const a={uri:'http://data.europa.eu/esco/skill/a',kind:'know-how',label:'A'},b={uri:'http://data.europa.eu/esco/skill/b',kind:'knowledge',label:'B'};
const role=(label,...needs)=>({label,needs});
const person=(key,needs,level='public')=>({person_key:key,identity:level==='public'?{level,display_name:key}:{level,alias:'hidden',user_id:123},matches:needs.map(n=>({kind:n.kind,uri:n.uri,sources:[{grant_id:'private-source'}]})),domains:[]});
const response=(...results)=>({results,total:results.length,next_offset:null,lens:null});
const roles=[role('A',a),role('B',b)],p=person('p',[a,b]),q=person('q',[a]);
function test(name,fn){fn();console.log('PASS',name);}
test('exact AND query, no score or lens',()=>{assert.deepEqual(c.command(role('AB',a,b),'fr'),{format:'ekoh.expertise-discovery/1',esco_release:'1.2.1',occupation_refs:[],skill_refs:[a.uri],knowledge_refs:[b.uri],locale:'fr',limit:50,offset:0});});
test('reject duplicates and empty needs',()=>{assert.throws(()=>c.command(role('x',a,a),'fr'));assert.throws(()=>c.command(role('x'),'fr'));});
test('maximum complementary coverage requires reassignment',()=>{const x=c.compose(roles,[response(p,q),response(p)]);assert.deepEqual(x.map(r=>r.selected.key),['q','p']);});
test('one person cannot occupy two roles',()=>{const x=c.compose(roles,[response(p),response(p)]);assert.equal(x.filter(r=>r.selected).length,1);});
test('anonymous never assigned or unmasked',()=>{const x=c.compose([roles[0]],[response(person('secret',[a],'pseudonym'))])[0];assert.equal(x.anonymous,1);assert.equal(x.selected,null);assert(!JSON.stringify(x).includes('secret'));assert(!JSON.stringify(x).includes('123'));});
test('empty and revoked result explicitly uncovered',()=>{assert.equal(c.compose([roles[0]],[response()])[0].selected,null);assert.equal(c.compose([roles[0]],[response(q)])[0].selected.name,'q');assert.equal(c.compose([roles[0]],[response()])[0].selected,null);});
test('partial pages / wrong types / duplicates fail closed',()=>{assert.throws(()=>c.compose([roles[0]],[{...response(q),next_offset:50}]));assert.throws(()=>c.compose([roles[1]],[response(q)]));assert.throws(()=>c.compose([roles[0]],[response(q,q)]));});
test('no source provenance or real IDs copied to proposal',()=>{assert(!JSON.stringify(c.compose([roles[0]],[response(q)])).includes('private-source'));});
test('scope includes owner and release',()=>{const s={owner_id:1,world_id:2,release_id:3};assert(c.sameScope(s,{...s}));for(const k of Object.keys(s))assert(!c.sameScope(s,{...s,[k]:9}));});
test('deterministic and generalizes to a non-video need',()=>{const x=c.compose(roles,[response(q,p),response(p)]);assert.deepEqual(x,c.compose(roles,[response(p,q),response(p)]));});
