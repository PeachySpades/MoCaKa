const fs=require('fs');const b=fs.readFileSync(process.argv[2]);
const jl=b.readUInt32LE(12);const j=JSON.parse(b.slice(20,20+jl).toString());
const acc=j.accessors;let tris=0;const mats=new Set();let mn=[1e9,1e9,1e9],mx=[-1e9,-1e9,-1e9];
for(const m of j.meshes)for(const p of m.primitives){const n=p.indices!=null?acc[p.indices].count:acc[p.attributes.POSITION].count;tris+=n/3;if(p.material!=null)mats.add(j.materials[p.material].name);const a=acc[p.attributes.POSITION];for(let i=0;i<3;i++){mn[i]=Math.min(mn[i],a.min[i]);mx[i]=Math.max(mx[i],a.max[i]);}}
const bv=j.bufferViews;let animBytes=0;for(const a of j.animations||[])for(const s of a.samplers){animBytes+=bv[acc[s.output].bufferView].byteLength/ (1)}
console.log(JSON.stringify({bytes:b.length,meshes:j.meshes.map(m=>m.name),nodes:j.nodes.length,joints:j.skins?.map(s=>s.joints.length),tris,materials:[...mats],bbox:[mn.map(v=>+v.toFixed(3)),mx.map(v=>+v.toFixed(3))],
anims:(j.animations||[]).length,animNames:(j.animations||[]).map(a=>a.name+':'+a.channels.length).join(' '),images:(j.images||[]).map(i=>i.mimeType+' '+bv[i.bufferView].byteLength),attrs:Object.keys(j.meshes[0].primitives[0].attributes),rootNodes:j.scenes[0].nodes.map(i=>({n:j.nodes[i].name,r:j.nodes[i].rotation,s:j.nodes[i].scale,t:j.nodes[i].translation}))}));
