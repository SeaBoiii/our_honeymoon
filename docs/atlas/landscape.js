/* A continuous relief surface for close approaches. The geometry and vertex
   colours are the same ones used by the sampler and by the full-island view. */
function finishLandscape(root){
  const noise=`
    float atlasHash(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
    float atlasNoise(vec2 p){
      vec2 cell=floor(p),f=fract(p);f=f*f*(3.-2.*f);
      return mix(mix(atlasHash(cell),atlasHash(cell+vec2(1.,0.)),f.x),
                 mix(atlasHash(cell+vec2(0.,1.)),atlasHash(cell+vec2(1.)),f.x),f.y);
    }`;
  root.traverse(o=>{
    if(!o.isMesh)return;
    const lake=/lake/i.test(o.name)||/lake/i.test(o.parent?.name||'');
    if(!lake){o.geometry.computeVertexNormals();o.material.flatShading=false;}
    else{o.material.roughness=.22;o.material.metalness=.08;}
    const m=o.material;
    m.onBeforeCompile=shader=>{
      shader.vertexShader='varying vec3 atlasWorld;\n'+shader.vertexShader.replace('#include <begin_vertex>',
        '#include <begin_vertex>\natlasWorld=(modelMatrix*vec4(transformed,1.)).xyz;');
      const tint=lake?`
        vec2 p=atlasWorld.xz;
        float waves=atlasNoise(vec2(p.x*64.+p.y*14.,p.y*248.))*.58+atlasNoise(vec2(p.x*26.-p.y*11.,p.y*86.))*.42;
        float broad=atlasNoise(p*3.8);
        float soft=1.-smoothstep(.002,.022,max(fwidth(p.x),fwidth(p.y)));
        diffuseColor.rgb=mix(diffuseColor.rgb*vec3(.88,.96,1.02),diffuseColor.rgb*vec3(1.06,1.04,.98),broad);
        diffuseColor.rgb*=.90+soft*(waves-.5)*.22;
        diffuseColor.rgb+=vec3(.028,.052,.058)*smoothstep(.66,.88,waves)*soft;`:`
        vec2 p=atlasWorld.xz;
        float coarse=atlasNoise(p*4.8)*.55+atlasNoise(p*21.)*.45;
        float detail=1.-smoothstep(.002,.042,max(fwidth(p.x),fwidth(p.y)));
        float grain=atlasNoise(p*118.)*.58+atlasNoise(p*340.)*.42;
        float height=atlasWorld.y;
        float plain=smoothstep(2.5,7.8,p.x)*(1.-smoothstep(-1.8,1.2,p.y))*(1.-smoothstep(.14,.30,height));
        // Riccarton and the airport suburbs are urban gardens on the plains.
        float suburb=1.-smoothstep(.45,.82,distance(p,vec2(16.56,-5.42)));
        plain*=1.-suburb;
        // Multi-scale organic Canterbury patchwork (replaces rigid checkerboard grid)
        vec2 warp=vec2(atlasNoise(p*2.6)-.5,atlasNoise(p*2.6+13.7)-.5)*.14;
        vec2 uvA=mat2(.956,-.292,.292,.956)*(p+warp)*vec2(8.5,5.2);
        vec2 uvB=mat2(.89,-.45,.45,.89)*(p-warp*.7)*vec2(4.2,6.4);
        vec2 parcelA=floor(uvA),parcelB=floor(uvB);
        float pick=step(.48,atlasHash(parcelB));
        vec2 boundary=mix(min(fract(uvA),1.-fract(uvA)),min(fract(uvB),1.-fract(uvB)),pick);
        float field=mix(atlasHash(parcelA),atlasHash(parcelB+7.1),pick);
        float hedge=1.-smoothstep(.008,.028,min(boundary.x,boundary.y));
        vec3 pasture=mix(vec3(.34,.47,.21),vec3(.64,.59,.35),field)*(.92+.15*grain);
        diffuseColor.rgb=mix(diffuseColor.rgb,pasture,plain*.44);
        diffuseColor.rgb*=1.-hedge*.18*plain*detail;
        float folds=atlasNoise(vec2(p.x*31.+p.y*12.,p.y*6.))*.60+grain*.40;
        diffuseColor.rgb*=.80+.28*coarse+detail*((grain-.5)*.22+(folds-.5)*.16);
        float outcrop=smoothstep(.44,.84,height)*smoothstep(.48,.84,folds);
        diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.41,.43,.40),outcrop*.28);`;
      shader.fragmentShader='varying vec3 atlasWorld;\n'+noise+'\n'+shader.fragmentShader.replace('#include <color_fragment>','#include <color_fragment>\n'+tint);
    };
    m.customProgramCacheKey=()=>lake?'atlas-water-2':'atlas-ground-3';m.needsUpdate=true;
  });
}
