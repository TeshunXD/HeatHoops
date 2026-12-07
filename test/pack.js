const fs=require('fs');const P=require('@turbowarp/packager');
(async()=>{const data=fs.readFileSync(process.argv[2]);const loaded=await P.loadProject(data);
const pk=new P.Packager();pk.project=loaded;pk.options.target='html';
pk.options.app.windowTitle='Heat Hoops 2K';pk.options.controls={...pk.options.controls,greenFlag:{enabled:false},stopSign:{enabled:false},fullscreen:{enabled:false}};
pk.options.autoplay=true;pk.options.highQualityPen=true;
const r=await pk.package();fs.writeFileSync(process.argv[3],Buffer.from(r.data));console.log('html',r.data.byteLength,'unsandboxed opt',JSON.stringify(pk.options.extensions||'').slice(0,80));})().catch(e=>{console.error(e);process.exit(1)});
