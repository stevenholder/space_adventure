import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { execFileSync, spawn } from 'node:child_process';
import { setTimeout as sleep } from 'node:timers/promises';

const here = path.dirname(fileURLToPath(import.meta.url));
const repo = path.resolve(here, '../..');
process.chdir(repo);
const mode = process.argv[2];
if (!['live', 'baseline', 'poses'].includes(mode)) throw Error('Choose live, baseline or poses');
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
for(const f of ['BuildReview.cs','BuildReview.tscn','PoseReview.cs','PoseReview.tscn'])
  fs.copyFileSync(path.join(here,f+(f.endsWith('.cs')?'.txt':'')),path.join(project,f));
run('dotnet',['build',path.join(project,'SpaceAdventure.csproj')]);
if(mode==='poses'){ await poses(process.argv[3]||'scout'); process.exit(0); }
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

// 45 blends (every 25 % of each frame's triangle) and the three presets, in 64
// poses each, against the two stock bodies in the same gear. Headless.
async function poses(set){
  const lanes=4, builds=[];
  for(const frame of ['char.player~B','char.player.f~C','char.player~D'])
    for(let m=0;m<=100;m+=25) for(let h=0;m+h<=100;h+=25) builds.push(frame+String(m).padStart(3,'0')+String(h).padStart(3,'0'));
  builds.push('char.player~B082008','char.player.f~C021049','char.player~D032060');
  const one=(cmd,args,log)=>new Promise((ok,fail)=>{ const f=fs.openSync(log,'w');
    spawn(cmd,args,{stdio:['ignore',f,f]}).on('error',fail).on('exit',code=>{fs.closeSync(f); code?fail(Error(`${cmd} exited ${code}, see ${log}`)):ok();}); });
  const split=list=>Array.from({length:lanes},(_,i)=>list.filter((_,k)=>k%lanes===i));
  await Promise.all(split(['char.player','char.player.f',...builds]).map((ids,i)=>one(godot,['--headless','--path',project,'res://PoseReview.tscn','--','-artDir',path.resolve('art'),'-out',out,'-builds',ids.join(','),'-set',set],path.join(out,`godot${i}.log`))));
  await Promise.all(split(builds).map((ids,i)=>one(blender,['-b','--factory-startup','--python-exit-code','1','-P',path.join(here,'poses.py'),'--',out,...ids.map(id=>id.replace('~','_'))],path.join(out,`blender${i}.log`))));
  const table={}; let rows=0;
  for(const f of fs.readdirSync(out).filter(f=>f.endsWith('.csv')&&!f.endsWith('.seen.csv'))) for(const line of fs.readFileSync(path.join(out,f),'utf8').trim().split(/\r?\n/).slice(1)){
    const [pose,group,,poke]=line.split(','), posed=pose.startsWith('POSED'), v=Number(poke); rows++;
    const t=(table[group]??={'clips worst cm2':0,'clips >1 cm2':0,'posed worst cm2':0,where:''});
    if(posed) t['posed worst cm2']=Math.max(t['posed worst cm2'],v);
    else { if(v>1) t['clips >1 cm2']++; if(v>t['clips worst cm2']){ t['clips worst cm2']=v; t.where=f.slice(0,-4)+' '+pose; } }
  }
  console.log(`${set}: skin showing outside its plate, ${builds.length} builds, ${rows} rows`); console.table(table);
  // What a player can see of it (cm2 of bare skin outside its own plate), and where one piece cuts into another (triangle pairs over standing).
  const see={}, cut={};
  for(const f of fs.readdirSync(out).filter(f=>f.endsWith('.seen.csv'))) for(const line of fs.readFileSync(path.join(out,f),'utf8').trim().split(/\r?\n/).slice(1)){
    const [pose,kind,part,value]=line.split(','), posed=pose.startsWith('POSED'), v=Number(value), key=kind==='seen'?part.replace(/_[lr](?=__|$)/g,''):part;
    const t=((kind==='seen'?see:cut)[key]??={'clips worst':0,'clips >1 cm2 / >50 pairs':0,'posed worst':0,where:''});
    if(posed) t['posed worst']=Math.max(t['posed worst'],v);
    else { if(v>(kind==='seen'?1:50)) t['clips >1 cm2 / >50 pairs']++; if(v>t['clips worst']){ t['clips worst']=v; t.where=f.slice(0,-9)+' '+pose; } }
  }
  const sorted=t=>Object.fromEntries(Object.entries(t).sort((a,b)=>b[1]['clips worst']-a[1]['clips worst']));
  console.log('skin a player can see'); console.table(sorted(see)); console.log('plate against plate'); console.table(cut); console.log('Results',out);
}
