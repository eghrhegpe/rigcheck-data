import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import bpy, sys, math
glb, bone_name, deg, out = sys.argv[-4], sys.argv[-3], float(sys.argv[-2]), sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
arm=[o for o in bpy.data.objects if o.type=='ARMATURE'][0]
body=max([o for o in bpy.data.objects if o.type=='MESH'], key=lambda m: len(m.data.vertices))
pb=arm.pose.bones[bone_name]; pb.rotation_mode='XYZ'
pb.rotation_euler=(math.radians(deg),0.0,0.0)
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get(); oe=body.evaluated_get(dg)
me=oe.to_mesh(); pts=[(oe.matrix_world @ v.co) for v in me.vertices]
xmin=min(p.x for p in pts); xmax=max(p.x for p in pts)
zmin=min(p.z for p in pts); zmax=max(p.z for p in pts); ymax=max(p.y for p in pts)
cx=(xmin+xmax)/2; cz=zmin+(zmax-zmin)*0.32
cam_data=bpy.data.cameras.new("C"); cam_data.type='ORTHO'; cam_data.ortho_scale=(zmax-zmin)*0.55
cam=bpy.data.objects.new("C",cam_data); bpy.context.scene.collection.objects.link(cam)
cam.location=(cx, ymax+3.0, cz); cam.rotation_euler=(math.pi/2,0,math.pi)
bpy.context.scene.camera=cam
sc=bpy.context.scene
sc.render.engine='BLENDER_WORKBENCH'
sc.display.shading.light='STUDIO'; sc.display.shading.color_type='SINGLE'
sc.display.shading.single_color=(0.62,0.62,0.62)
sc.render.resolution_x=512; sc.render.resolution_y=512
if sc.world is None: sc.world=bpy.data.worlds.new("W")
sc.render.filepath=out
bpy.ops.render.render(write_still=True)
print("RENDERED", out)
