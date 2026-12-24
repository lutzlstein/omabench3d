# Headless import of the CPU-load kit (art/blender/cpu_kit.py): pedestrians (classic slots, bound at runtime)
# and Chaos debris props (CC0 X_* slots -> the existing MI_* instances from make_cc0_materials.py).
# Only these FBX files are touched, so the rest of the content stays byte-identical.
import unreal, os, glob
EAL = unreal.EditorAssetLibrary
proj = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
src = os.path.join(proj, "art", "export"); MESH = "/Game/OmaBench/Meshes"
files = sorted(glob.glob(os.path.join(src, "SM_Ped*.fbx")) + glob.glob(os.path.join(src, "SM_Debris*.fbx")))
tasks = []
for f in files:
    t = unreal.AssetImportTask(); t.filename = f; t.destination_path = MESH; t.automated = True; t.replace_existing = True; t.save = True
    o = unreal.FbxImportUI()
    o.import_mesh = True; o.import_materials = False; o.import_textures = False; o.import_as_skeletal = False; o.import_animations = False
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    sm = o.static_mesh_import_data
    sm.combine_meshes = True; sm.generate_lightmap_u_vs = False; sm.auto_generate_collision = False
    sm.normal_import_method = unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm.set_editor_property("build_nanite", False)
    t.options = o; tasks.append(t)
import sys
if "--assign-only" not in sys.argv and not os.environ.get("OMAB_ASSIGN_ONLY"): unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
# (Interchange may finish the import after this script; Scripts/import_cpu_assets.py is run a second time with
#  OMAB_ASSIGN_ONLY=1 to bind the CC0 instances on the final assets.)
n = 0
for f in files:
    name = os.path.splitext(os.path.basename(f))[0]; sm = EAL.load_asset(f"{MESH}/{name}")
    if not sm: unreal.log_error("OMABENCH_CPU missing " + name); continue
    mats = sm.get_editor_property("static_materials")
    for i, m in enumerate(mats):   # (array elements are copies in Python: set through the mesh)
        s = str(m.get_editor_property("material_slot_name")).split(".")[0]
        if s.startswith("X_"):
            mi = EAL.load_asset(f"/Game/OmaBench/CC0/MI_{s[2:]}")
            if mi: sm.set_material(i, mi); n += 1
            else: unreal.log_error("OMABENCH_CPU no MI for " + s)
    if name.startswith("SM_Debris") and name != "SM_DebrisChunk": sm.set_editor_property("lod_group", "SmallProp")
    EAL.save_loaded_asset(sm)
    unreal.log("OMABENCH_CPU %s slots=%s lods=%d" % (name, [str(m.get_editor_property('material_slot_name')) for m in mats], sm.get_num_lods()))
unreal.log("OMABENCH_CPU_DONE %d meshes, %d CC0 slots" % (len(files), n))
