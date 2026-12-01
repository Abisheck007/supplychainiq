// Run from frontend: node --test tests/evaluation-model.test.cjs
const assert = require('node:assert/strict');
const { test } = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const Module = require('node:module');
const source = path.resolve(__dirname, '../src/pages/evaluations/model.ts');
const result = ts.transpileModule(fs.readFileSync(source,'utf8'), {compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020},reportDiagnostics:true});
assert.equal(result.diagnostics.filter(d=>d.category===ts.DiagnosticCategory.Error).length,0);
const loaded = new Module(source,module); loaded.filename=source; loaded._compile(result.outputText,source);
const {buildEvaluationRequest,scoreText,gateFrom,typeLabel,dateTime} = loaded.exports;
test('answer permits empty actual evidence',()=>assert.deepEqual(buildEvaluationRequest('answer',{expected_answer:'250',actual_answer:''}),{evaluation_type:'answer',data:{expected_answer:'250',actual_answer:''}}));
test('answer rejects empty expected evidence',()=>assert.throws(()=>buildEvaluationRequest('answer',{}),/required/));
test('RAG creates a trimmed context array',()=>assert.deepEqual(buildEvaluationRequest('rag',{query:'stock',answer:'stock',contexts:'stock 250\n\n warehouse A '}).data.contexts,['stock 250','warehouse A']));
test('agent requires explicit boolean outcome',()=>{assert.throws(()=>buildEvaluationRequest('agent',{expected_agent:'inventory_agent'}),/outcome/);assert.equal(buildEvaluationRequest('agent',{expected_agent:'inventory_agent',success:'false'}).data.success,false);});
test('workflow expected steps required, missing completed steps allowed',()=>{assert.throws(()=>buildEvaluationRequest('workflow',{}),/expected step/);assert.deepEqual(buildEvaluationRequest('workflow',{expected_steps:'inventory\nsupplier'}).data.completed_steps,[]);});
test('business requires actual JSON objects and nonempty expectations',()=>{for(const input of ['null','[]','nope','{}'])assert.throws(()=>buildEvaluationRequest('business',{expected_conditions:input,result:'{}'}));assert.deepEqual(buildEvaluationRequest('business',{expected_conditions:'{"quantity":250}',result:'{"quantity":200}'}).data.result,{quantity:200});});
test('zero differs from missing and invalid scores',()=>{assert.equal(scoreText(0),'0.00%');for(const v of [null,undefined,NaN,Infinity,'0.5',-1,2])assert.equal(scoreText(v),'—');});
test('gate uses actual booleans',()=>{assert.equal(gateFrom(true),'passed');assert.equal(gateFrom(false),'failed');assert.equal(gateFrom('true'),'unknown');});
test('unknown type and invalid date are safe',()=>{assert.equal(typeLabel('__proto__'),'Other / legacy');assert.equal(dateTime('bad'),'—');assert.equal(dateTime('2026-12-01T00:00:00'),dateTime('2026-12-01T00:00:00Z'));});

test('business rejects unsafe JSON numbers before serialization',()=>{for(const input of ['{"quantity":1e999}','{"id":9007199254740993}'])assert.throws(()=>buildEvaluationRequest('business',{expected_conditions:input,result:'{}'}),/safe numeric range/);});
