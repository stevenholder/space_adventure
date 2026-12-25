import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFileSync, spawn } from 'node:child_process';
import { setTimeout as sleep } from 'node:timers/promises';

const here = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(here, '../..');
process.chdir(repo);
const mode = process.argv[2];
if (!['live', 'baseline'].includes(mode)) throw Error('Choose live or baseline');
fs.mkdirSync('art/build',{recursive:true});
const work = fs.mkdtempSync('art/build/armor-');
const out = path.resolve(work, 'output');
const project = path.resolve(work, 'client/godot');
const name = 'sa-' + path.basename(work).toLowerCase();
const run = (cmd,args,opts={}) => execFileSync(cmd,args,{stdio:'inherit', ...opts});
const blender = process.env.BLENDER || 'blender';
const godot = process.env.GODOT || 'godot';
console.log('Review directory',out);
fs.mkdirSync(path.join(out,'Review'),{recursive:true});
const files = execFileSync('git',['ls-files','-z','client',...(mode==='live'?['server']:[])],{encoding:'utf8'});
for(const f of files.split('\0').filter(Boolean)){
  const dest=path.join(work,f);
  fs.mkdirSync(path.dirname(dest),{recursive:true});
  fs.copyFileSync(f,dest);
}
for(const f of ['BuildReview.cs','BuildReview.tscn'])
  fs.copyFileSync(path.join(here,f+(f.endsWith('.cs')?'.txt':'')),path.join(project,f));
run('dotnet',['build',path.join(project,'SpaceAdventure.csproj')]);
let started=false;
try {
  if(mode==='live'){
    const patch=fs.readFileSync(path.join(here,'fixture.patch'),'utf8').replaceAll('\r\n','\n');
    run('git',['apply','--ignore-space-change','--directory='+work.replaceAll('\\','/'),'-'],{input:patch,stdio:['pipe','inherit','inherit']});
    run('docker',['build','-f','Dockerfile.server','-t',name,work]);
    run('docker',['run','--rm','-d','--name',name,'-e','SA_GUESTS=1','-e','SA_ORBITAL_TRAINING=0','-e','SA_WORLD=home','-p','127.0.0.1:29125:8080',name]);
    started=true;
    for(let i=0;i<60;i++){
      try { if((await fetch('http://127.0.0.1:29125/version',{signal:AbortSignal.timeout(1000)})).ok) break; } catch {}
      if(i===59) throw Error('Test server did not start');
      await sleep(500);
    }
  } else fs.copyFileSync(path.join(here,'baseline/speed.csv'),path.join(out,'baseline.csv'));
  const log=path.join(out,'Review','Godot.log');
  run(godot,['--path',project,'--log-file',log,'--resolution','1800x900','res://BuildReview.tscn','--','-artDir',path.resolve('art')],{timeout:900000});
  if(!fs.readFileSync(log,'utf8').includes('COMPLETE'))throw Error('Capture incomplete');
} finally {
  if(started) run('docker',['stop',name]);
}
// The two Blender stages read the same capture and share nothing else.
await Promise.all(['measure.py','video.py'].map(script=>new Promise((ok,fail)=>
  spawn(blender,['-b','--factory-startup','--python-exit-code','1','-P',path.join(here,script),'--',out],{stdio:'inherit'})
    .on('error',fail).on('exit',code=>code?fail(Error(script+' exited '+code)):ok()))));
console.log('Results',path.join(out,'Review'));
