/* No server, no network, no real user. Validate the real UI form serializers. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const file = path.resolve(__dirname,'../modules/ekoh/personal/contracts.ts');
const compiled = ts.transpileModule(fs.readFileSync(file,'utf8'),{fileName:file,compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022},reportDiagnostics:true});
assert.equal(compiled.diagnostics.length,0);
const m={exports:{}};
new Function('module','exports',compiled.outputText)(m,m.exports);
const c=m.exports;
const form=(values)=>{const f=new FormData();for(const [k,v] of Object.entries(values)) f.set(k,String(v));return f;};
const uri='http://data.europa.eu/esco/skill/8efb6150-2c43-4109-b3cd-41c3451698ea';
const role='http://data.europa.eu/esco/occupation/4910419f-b4af-4f59-b544-9dbebc8a74f0';
const knowledge='http://data.europa.eu/esco/skill/97902800-f9e0-4a73-8826-6cc42f874a18';
const id='11111111-1111-4111-8111-111111111111';
const exp=c.experience(form({context_kind:'employment',organization_label:'Fixture',role_title:'Technician',start:'2026-01-01',task:'Test task',contribution:'Test contribution',performance_state:'performed_claimed',skill_refs:uri,occupation_refs:role,knowledge_refs:knowledge}));
const base={kind:'know-how',uri,experience_id:id,experience_revision:2,valuations:'[]',evidence_refs:'urn:example:evidence:1',assessed_on:'2026-12-07',valuation_context:'Synthetic fixture',measure_quality:0,measure_mastery:85,measure_frequency:70,measure_ability_to_teach:'false'};
const comp=c.competence(form(base));
const grant=c.consent(form({recipient_id:1,organization_scope_id:7,starts_at:'2026-12-07T09:00:00Z',expires_at:'2027-01-07T09:00:00Z',field_valuations:'on',field_note:'on'}),'competence',{competence_id:id,revision:2,state:'declared',declaration:comp},'calculation');
const lensForm={lens_name:'Fixture Lens',mapping:'published_direct',weight_quality:30,weight_expertise:50,weight_frequency:20,scales:JSON.stringify(c.defaultScales)};
const lens=c.lens(form(lensForm));
const discovery=c.discovery(form({...lensForm,domain_codes:'0715,0713',skill_refs:uri,organization_scope_id:7,min_score:0}),'fr',25);
const searchRefs=c.discovery(form({occupation_refs:role,knowledge_refs:knowledge}),'en');
const cases=[
 ['experience exact typed references',()=>{assert.deepEqual(exp.semantic_refs,{occupation_refs:[role],skill_refs:[uri],knowledge_refs:[knowledge]});assert(!('owner_id' in exp));assert(!('outcome' in exp));}],
 ['explicit zero, boolean false and blank unknown',()=>{assert.deepEqual(comp.valuations.map(v=>v.value),[0,85,70,false]);assert(comp.valuations.every(v=>v.basis==='self_assessed'&&!('assessed_by'in v)));assert(!comp.valuations.some(v=>v.dimension==='complexity'));}],
 ['existing valuations and exact linked revision',()=>{const v=c.competence(form({...base,valuations:JSON.stringify([comp.valuations[0]]),measure_quality:'',measure_mastery:'',measure_frequency:'',measure_ability_to_teach:''}));assert.equal(v.valuations.length,1);assert.equal(v.experience.revision,2);}],
 ['withdrawal is terminal command not data overwrite',()=>{assert.deepEqual(c.command(3,null),{revision:3,withdrawn:true});assert.deepEqual(c.command(1,exp),{revision:1,declaration:exp});}],
 ['consent exact revision and purpose-specific allowlist',()=>{assert.deepEqual(grant.fields,['kind','uri','valuations']);assert.equal(grant.revision,2);assert.equal(grant.recipient_id,1);assert.equal(grant.organization_scope_id,7);assert.equal(grant.starts_at,'2026-12-07T09:00:00.000Z');}],
 ['discovery excludes unrelated fields',()=>{assert.equal(searchRefs.lens,undefined);assert.equal(searchRefs.min_score,undefined);assert.equal(discovery.offset,25);assert.equal(discovery.min_score,0);assert.deepEqual(discovery.domain_codes,['0715','0713']);}],
 ['Lens scale matches the source method, not a hidden conversion',()=>{assert.equal(lens.scales.quality.method,comp.valuations[0].method);assert.equal(lens.scales.quality.scale,comp.valuations[0].scale);assert.equal(lens.max_age_days,null);assert.throws(()=>c.lens(form({...lensForm,weight_quality:0,weight_expertise:0,weight_frequency:0})));}],
 ['invalid inputs fail explicitly',()=>{assert.throws(()=>c.positive('0'));assert.throws(()=>c.numberIn('',0,100));assert.throws(()=>c.jsonArray('{}'));assert.throws(()=>c.jsonObject('[]'));assert.throws(()=>c.competence(form({...base,measure_quality:101})));}],
];
for(const [name,check] of cases){check();if(!process.argv.includes('--fixtures'))console.log('PASS',name);}
if(process.argv.includes('--fixtures'))process.stdout.write(JSON.stringify({experience:c.command(1,exp),competence:c.command(2,comp),consent:grant,lens,discovery,searchRefs}));
else console.log(`${cases.length}/${cases.length} frontend contract tests passed`);
