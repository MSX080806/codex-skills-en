/** Evaluate once, export the complete scene, and keep geometry checks with the outputs. */
import { loadSculta } from 'sculta-3d';
import { readFile, writeFile, mkdir, lstat } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { resolve, dirname, basename, extname } from 'node:path';

const [file, target, ...args] = process.argv.slice(2);
const requested = [];
const expected = new Map();
for (const arg of args) {
  if (!arg.startsWith('--expect=')) {
    requested.push(arg);
    continue;
  }
  const [name, spec, ...extra] = arg.slice(9).split(':');
  const fields = (spec || '').split(',');
  const values = fields.map(Number);
  if (!name || extra.length || expected.has(name) || fields.length !== 4 ||
      fields.some(s => !s.trim()) || !values.every(Number.isFinite) ||
      values.slice(0,3).some(v => v <= 0) || values[3] < 0) {
    throw Error('Use one --expect=part:X,Y,Z,tolerance per part in declared model units');
  }
  expected.set(name, {size: values.slice(0,3), tolerance: values[3]});
}
if (!file || !target || extname(file).toLowerCase() !== '.sculta') {
  throw Error('Usage: node build.mjs part.sculta output_basename [step glb png svg stl obj 3mf] [--expect=part:X,Y,Z,tolerance]');
}
const formats = new Set(requested.length ? requested : ['step','glb','png','svg']);
for (const fmt of formats) {
  if (!['step','glb','png','svg','obj','stl','3mf'].includes(fmt)) throw Error('Unknown format '+fmt);
}
const prefix=resolve(target);
const paths=new Map([...formats,'sculta.check.json'].map(ext=>[ext,prefix+'.'+ext]));
for (const name of paths.values()) {
  try { await lstat(name); throw Error('Choose a new output name: '+name); }
  catch (e) { if(e.code!=='ENOENT') throw e; }
}
const src=await readFile(resolve(file));
const code=src.toString('utf8').replace(/^\uFEFF/,'');
const declarations = [...code.matchAll(/^\s*units\(\s*"(mm|cm|m|in|ft|um)"\s*\)/gm)];
if (declarations.length !== 1) {
  throw Error('Specify units in the source, e.g. units("mm")');
}
const sha256=data=>createHash('sha256').update(data).digest('hex');
const engine=await loadSculta();
const session=engine.createSession();
try {
  const result=session.eval(code,{strict:true});
  if (!result.ok || !Object.keys(result.parts??{}).length) throw Error(result.text || 'No valid part');
  for (const [part,x] of Object.entries(result.parts)) {
    if (!x.watertight || !x.consistent_winding || x.non_manifold_edges || x.non_manifold_verts ||
        x.boundary_edges || x.degenerate_faces || x.nan_verts || !(x.volume>0)) {
      throw Error('Review mesh topology for '+part);
    }
  }
  const units = declarations[0][1];
  const reported = result.text.match(/\bunit=([a-z]+)\b/);
  if (reported && reported[1] !== units) throw Error('Declared and evaluated units differ');
  const dimensions = [];
  for (const [part, {size, tolerance}] of expected) {
    const actual = result.parts[part]?.size;
    if (!Array.isArray(actual) || actual.length !== 3 || !actual.every(Number.isFinite)) {
      throw Error('Missing part or invalid bounding box: '+part);
    }
    const error = actual.map((v,i) => Math.abs(v-size[i]));
    if (error.some(e => e > tolerance)) {
      throw Error(part+' size '+actual+' differs from '+size+' +/- '+tolerance+' '+units);
    }
    dimensions.push({part, expected:size, actual, tolerance, absolute_error:error});
  }
  const helpers=session.syncStatus().consumed_helpers || [];
  if (helpers.length) throw Error('Check for extra parts, rename construction helpers with _: '+helpers);
  const lint=session.lint();
  const data=new Map();
  const hashes={};
  for (const fmt of formats) {
    const bytes=Buffer.from(fmt==='png' ? session.exportScenePngBytes(1080,'quad') :
                  fmt==='svg' ? session.exportSceneSvg() : session.exportSceneBytes(fmt));
    if (!bytes.length) throw Error('Empty '+fmt);
    if (fmt==='glb' && (bytes.toString('ascii',0,4)!=='glTF' || bytes.readUInt32LE(8)!==bytes.length))
      throw Error('Invalid GLB header');
    if (fmt==='step' && (!bytes.includes('ISO-10303-21;') || !bytes.includes('END-ISO-10303-21;')))
      throw Error('Incomplete STEP');
    data.set(fmt,bytes);
    hashes[basename(paths.get(fmt))]=sha256(bytes);
  }
  const meta={source:basename(file),source_sha256:sha256(src),strict:true,scene:true,units,dimensions,
    result,lint,sha256:hashes};
  data.set('sculta.check.json',JSON.stringify(meta,null,2));
  await mkdir(dirname(prefix),{recursive:true});
  for (const [fmt,bytes] of data) await writeFile(paths.get(fmt),bytes,{flag:'wx'});
  console.log(result.text,lint.text,[...paths.values()].join('\n'));
} finally {
  session.free();
}
