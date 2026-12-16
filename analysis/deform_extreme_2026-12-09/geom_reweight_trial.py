import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import bpy, sys, numpy as np
# 试验脚本（2026-12-09）：几何法重绑权重，验证「单影响能否被救」
# 用法：blender -b --factory-startup -P geom_reweight_trial.py -- <in.blend> <out.glb>
# 结论：膝 166.9x→6.09x，但肩/髋仍有 25–177x，只证明方向，不达交付质量。
from collections import Counter
blend, outglb = sys.argv[-2], sys.argv[-1]
bpy.ops.wm.open_mainfile(filepath=blend)
arm=max([o for o in bpy.data.objects if o.type=='ARMATURE'], key=lambda a: len(a.data.bones))
body=max([o for o in bpy.data.objects if o.type=='MESH'], key=lambda m: len(m.data.vertices))
bones=[b for b in arm.data.bones if b.name.startswith('DEF-')]
names=[b.name for b in bones]
heads=np.array([list(arm.matrix_world @ b.head_local) for b in bones])
tails=np.array([list(arm.matrix_world @ b.tail_local) for b in bones])
P=np.array([list(body.matrix_world @ v.co) for v in body.data.vertices])
seg=tails-heads; L=(seg**2).sum(1); L[L<1e-12]=1e-12
D=np.stack([np.linalg.norm(p-(heads+seg*np.clip(((p-heads)*seg).sum(1)/L,0,1)[:,None]),axis=1) for p in P])
K=3
idx=np.argsort(D,axis=1)[:,:K]
dmin=D[np.arange(len(P)),idx[:,0]]
W=np.zeros((len(P),K))
for k in range(K):
    d=D[np.arange(len(P)),idx[:,k]]
    W[:,k]=np.where(d<=dmin*1.6, 1.0/np.maximum(d,1e-4)**4, 0.0)
s=W.sum(1)[:,None]; W=np.divide(W,s,out=np.zeros_like(W),where=s>0)
edges=np.array([[e.vertices[0],e.vertices[1]] for e in body.data.edges])
for _ in range(3):
    acc=np.zeros_like(W); cnt=np.zeros(len(P))
    np.add.at(acc,edges[:,0],W[edges[:,1]]); np.add.at(acc,edges[:,1],W[edges[:,0]])
    np.add.at(cnt,edges[:,0],1); np.add.at(cnt,edges[:,1],1)
    m=cnt>0; W[m]=0.5*W[m]+0.5*(acc[m]/cnt[m,None]); W/=W.sum(1)[:,None]
for vg in list(body.vertex_groups): body.vertex_groups.remove(vg)
groups={n:body.vertex_groups.new(name=n) for n in names}
for vi in range(len(P)):
    for k in range(K):
        w=float(W[vi,k])
        if w>1e-4: groups[names[idx[vi,k]]].add([vi],w,'REPLACE')
print("DIST", dict(sorted(Counter(sum(1 for g in v.groups if g.weight>0) for v in body.data.vertices).items())))
bpy.ops.object.select_all(action='DESELECT'); body.select_set(True); arm.select_set(True)
bpy.context.view_layer.objects.active=arm
bpy.ops.export_scene.gltf(filepath=outglb, export_format='GLB', use_selection=True, export_animations=False)
print("EXPORTED", outglb)
