import maya.cmds as cmds
from maya.api import OpenMaya as om
from pipe.library.utilities.validate.ds_validate import validate_chain

from pathlib import Path
import json

LIBRARY_DIR = Path(__file__).resolve().parent.parent
AIM_AXIS_VECTORS = {'X': (1, 0, 0), 'Y': (0, 1, 0), 'Z': (0, 0, 1), '-X': (-1, 0, 0), '-Y': (0, -1, 0), '-Z': (0, 0, -1)}

global CURVES_JSON
CURVES_JSON = (
    LIBRARY_DIR
    / "rigging"
    / "rig_type"
    / "builders"
    / "ds_nurbs_curves.json"
)

def get_selected_joints_hier(chain, start, end):

    chain_list = []

    # Need to add listRelatives command here for chain building to be more robust. 
    # including anytime that I have called it prior to calling this function in the limb builder code.

    for joint in chain:
        child = cmds.listRelatives(joint, children= True, type='joint', ad= True)
        if child and joint != start:
            if end in child:
                chain_list.append(joint)
            else:
                continue
    
    print(f"Getting joint hierarchy from {start} to {end} in chain: {chain_list}")

    chain_heir = [start] + chain_list + [end]
    validate_chain(chain_heir)

    return chain_heir

def make_chain(name, trg_chain, start, end):

    print(f"Making chain: {name} from {start} to {end} with target chain: {trg_chain}")
            
    main_chain = get_selected_joints_hier(trg_chain, start, end)
    built_chain = [name + i for i in main_chain]

    selection_parent = cmds.listRelatives(start, p= True) # this needs work, currently only works if start joint has a parent,
    # will need to consider how to deal with with first selected joint parents in cases of clavicles etc...

    for j, joint in enumerate(built_chain):
        print(f"Creating joint: {joint} at position of {main_chain[j]}")
        new_joint = cmds.createNode('joint', n = joint)
        cmds.xform(new_joint, worldSpace=True, matrix=cmds.xform(main_chain[j], query=True, worldSpace=True, matrix=True))
        cmds.makeIdentity(new_joint, apply=True, t=0, r=1, s=0)
        if j == 0:
            if selection_parent:
                cmds.parent(new_joint, selection_parent)
            else:
                cmds.parent(new_joint, w= True)
        else:
            cmds.parent(new_joint, built_chain[j-1])

    print(f"Built chain: {built_chain}")

    return built_chain

# This will be for something fancier when i want save custom nurb controls to a json, for later. This means i would need to store all my nurb controls on the same json, for conistency.
def get_nurbs_points(nurbs):
    '''# Note: degree for the curve, but for knots it is spans+degree - 1
        shape = cmds.listRelatives(nurbs, s=True, f=True)[0]
        num_cvs = cmds.getAttr(shape + ".controlPoints", size=True)
        curve_degree = cmds.getAttr(f'{nurbs}.degree') 
        print(num_cvs, curve_degree)
        
        shapes = cmds.listRelatives(nurbs, shapes=True)
        form = cmds.getAttr(f"{shapes[0]}.form")
        print(form)
        
        knots = list(range(num_cvs + curve_degree - 1))
        
        print(knots)
        
        cv_positions = []

        for i in range(num_cvs):
            # Query world-space position of each CV
            # Format for querying components is 'curveName.cv[index]'
            pos = cmds.pointPosition(f'{nurbs}.cv[{i}]', world=True)
            cv_positions.append(pos)
            
        curve_node = cmds.curve(n='myNurbsCurve', d=curve_degree, p=cv_positions, per = True, k=[-2, -1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
        cmds.curve( p =[(0.783611624891225, 0.0, -0.7836116248912237), (-1.2643170607829324e-16, 0.0, -1.1081941875543877), (-0.7836116248912243, 0.0, -0.7836116248912242), (-1.108194187554388, 0.0, 0.0), (-0.7836116248912245, 0.0, 0.7836116248912237), (-3.3392053635905195e-16, 0.0, 1.1081941875543881), (0.7836116248912238, 0.0, 0.7836116248912246), (1.108194187554388, 0.0, 8.881784197001252e-16), (0.783611624891225, 0.0, -0.7836116248912237), (-1.2643170607829324e-16, 0.0, -1.1081941875543877), (-0.7836116248912243, 0.0, -0.7836116248912242)],
        per = True, d=3, k=[-2, -1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
            
        return print(cv_positions)'''
    return

### Function to calculate the centroid of a set of nodes ###
def to_vertices(node_array):
    """Swap mesh components (edges, faces) for their unique vertices; leave everything else as-is."""
    vertices, others = [], []
    for node in node_array:
        converted = cmds.polyListComponentConversion(node, toVertex=True) if "." in node else None
        if converted:
            vertices += converted
        else:
            others.append(node)
    if vertices:  # cmds.ls([]) would list the whole scene
        vertices = list(dict.fromkeys(cmds.ls(vertices, flatten=True)))
    return vertices + others

def get_centroid(node_array):
    if not node_array:
        cmds.warning("No nodes were provided.")
        return None
    
    node_array = to_vertices(node_array)
    posX, posY, posZ = 0, 0, 0  # Initialize positions

    for node in node_array:
        position = cmds.xform(node, query=True, translation=True, worldSpace=True)
        posX += position[0]
        posY += position[1]
        posZ += position[2]

    # Calculate the centroid as the average position
    node_count = len(node_array)
    centroid = [posX / node_count, posY / node_count, posZ / node_count]
    return centroid

def centroid_run(object=None):
    if object is None:
        cmds.warning("No target object was provided.")
        return
    
    # Get selected nodes and calculate their centroid
    selected_nodes = cmds.ls(selection=True, flatten=True)
    cmds.select(clear=True)  # Deselect everything
    centroid_position = get_centroid(selected_nodes)

    cmds.xform(object, worldSpace=True, translation=centroid_position)

def create_joint(tags = None):
    joint = cmds.joint()
    cmds.addAttr(longName='objectTag', dataType='string')
    cmds.setAttr(f"{joint}.objectTag", "ds_object", type="string")

    if tags:
        for tag_name, tag_value in tags.items():
            cmds.addAttr(joint, longName=tag_name, dataType='string')
            cmds.setAttr(f"{joint}.{tag_name}", tag_value, type="string")

    cmds.select(joint, deselect=True)
    return joint

# TODO: Remember to compensate for tag renames

def is_ds_object(node):
    if not cmds.objExists(node):
        return False
    if not cmds.attributeQuery("objectTag", node=node, exists=True):
        return False
    if cmds.getAttr(f"{node}.objectTag") != "ds_object":
        return False
    return True

def delete_node(node):
    if cmds.objExists(node):
        cmds.delete(node)

def node_uuid(node):
    return cmds.ls(node, uuid=True)[0]

def node_path(uuid):
    """Resolve a Maya UUID to the node's current long path, or None if it is gone."""
    nodes = cmds.ls(uuid, long=True) if uuid else None
    return nodes[0] if nodes else None

def world_rotation(node):
    """World-space XYZ rotation in degrees, read from the world matrix so rotate order doesn't matter."""
    matrix = om.MMatrix(cmds.xform(node, query=True, worldSpace=True, matrix=True))
    rotation = om.MTransformationMatrix(matrix).rotation().reorder(om.MEulerRotation.kXYZ)
    return [om.MAngle(angle).asDegrees() for angle in (rotation.x, rotation.y, rotation.z)]

def create_preview_joint(name):
    control = create_saved_curve("axis", name)
    if control:
        for shape in cmds.listRelatives(control, shapes=True, fullPath=True) or []:
            cmds.setAttr(f"{shape}.alwaysDrawOnTop", True)
    return add_to_preview_grp(control, "PreviewJoints")

def create_preview_joint_link(parent, target):
    # Callers pass long paths; only the leaf is usable in a node name.
    target = target.split("|")[-1]
    curve = cmds.curve(degree=1, point=[(0, 0, 0), (0, 1, 0)], name=f"{target}_Link_Curve")
    cmds.setAttr(f"{curve}.alwaysDrawOnTop", True)
    cmds.setAttr(f"{curve}.overrideEnabled", True)
    cmds.setAttr(f"{curve}.overrideDisplayType", 2)
    group = cmds.group(curve, name=f"{target}_Link")
    curve = cmds.listRelatives(group, children=True, fullPath=True)[0]
    for index, driver in enumerate((parent, target)):
        cluster, handle = cmds.cluster(f"{curve}.cv[{index}]")
        
        cmds.parent(handle, group)
        cmds.pointConstraint(driver, handle)

    return add_to_preview_grp(group, "PreviewLinks")

def add_to_preview_grp(obj, subgroup):

    preview_group = "|PreviewGroup"
    if cmds.objExists(preview_group) == False:
        preview_group = cmds.group(empty= True, name= preview_group)
        preview_group = cmds.ls(preview_group, long = True)[0]

    group = f"{preview_group}|{subgroup}"
    if cmds.objExists(group) == False:
        group = cmds.group(empty= True, name= subgroup, parent= preview_group)
        group = cmds.ls(group, long = True)[0]

    return cmds.ls(cmds.parent(obj, group)[0], long = True)[0]

def create_preview_aimconstraint(parent, target, primary_axis, secondary_axis):
    return cmds.aimConstraint(target, parent, aim= AIM_AXIS_VECTORS[primary_axis], upVector= AIM_AXIS_VECTORS[secondary_axis], wut="scene")[0]

def create_preview_orientconstraint(source, target):
    # Planarized end joint: copy its parent's world orientation.
    return cmds.orientConstraint(source, target)[0]

def set_preview_aimconstraint_up_vector(constraint, up_vector):
    #setAttr "Joint_1_PreviewJoint_aimConstraint1.worldUpType" 3
    #setAttr "Joint_1_PreviewJoint_aimConstraint1.worldUpVectorX" 1;
    #setAttr "Joint_1_PreviewJoint_aimConstraint1.worldUpVectorY" 3;
    #setAttr "Joint_1_PreviewJoint_aimConstraint1.worldUpVectorZ" 0;
    cmds.setAttr(f"{constraint}.worldUpType", 3)
    return cmds.setAttr(f"{constraint}.worldUpVector", *up_vector)

def chain_normal(positions):
    """Average plane normal of a joint chain. Unit MVector, or None if straight.

    OpenMaya changes ^ on MVector to mean the cross product.
    Example (shoulder (0,0,0), elbow (10,0,-2), wrist (20,0,0)):
    u = B - A = (10, 0, -2)     upper arm
    v = C - B = (10, 0,  2)     forearm
    x = u.y*v.z - u.z*v.y = 0*2     - (-2)*0  =   0
    y = u.z*v.x - u.x*v.z = (-2)*10 - 10*2    = -40
    z = u.x*v.y - u.y*v.x = 10*0    - 0*10    =   0
    Result (0, -40, 0) points straight down; .normal() gives (0, -1, 0).
    """
    total = om.MVector()
    for a, b, c in zip(positions, positions[1:], positions[2:]):
        n = (b - a) ^ (c - b)
        if total.length() and n * total < 0:    # dot < 0 -> opposite way
            n = -n
        total += n 

    return total.normal() if total.length() > 1e-6 else None

def create_saved_curve(curve_name=None, name="null"):

    def apply_curve_color(shape, color_name, palette):
        if color_name is not None:
            if color_name not in palette:
                raise ValueError(f"Unknown curve colour '{color_name}'. Available: {', '.join(palette)}")
            cmds.setAttr(f"{shape}.overrideEnabled", True)
            cmds.setAttr(f"{shape}.overrideColor", palette[color_name])
        return

    with CURVES_JSON.open(encoding="utf-8") as file:
        data = json.load(file)

    controls = data['controls']

    curve_name = curve_name.strip()

    if curve_name not in controls:
        available = ', '.join(controls)
        cmds.warning(f"Unknown control '{curve_name}'. Available controls: {available}")
        return None
    
    curves = controls[curve_name]['curves']
    if not curves:
        raise ValueError('This control contains no curve shapes.')

    # The library stores centimetres; cmds.curve interprets numeric coordinates
    # in the scene's current linear units.
    
    if data.get('units') != 'cm':
        raise ValueError('Expected a curve library using cm units.')
    
    scale = om.MDistance(1.0, om.MDistance.kCentimeters).asUnits(om.MDistance.uiUnit())
    previous_selection = cmds.ls(selection=True, long=True) or []
    control = None
    temporary = None
    cmds.undoInfo(openChunk=True, chunkName='Test saved curve')

    try:
        control = cmds.createNode('transform', name=f"{name}_PreviewJoint")
        for index, curve in enumerate(curves, start=1):
            points = [[value * scale for value in point] for point in curve['points']]
            temporary = cmds.curve(
                degree=curve['degree'], point=points,
                knot=curve['knots'], periodic=curve['periodic'],
            )
            shapes = cmds.listRelatives(temporary, shapes=True, fullPath=True) or []
            for shape in shapes:
                parented = cmds.parent(shape, control, shape=True, relative=True)[0]
                renamed = cmds.rename(parented, f'{control}Shape{index:02d}')
                apply_curve_color(renamed, curve.get('color'), data['colors'])
            cmds.delete(temporary)
            temporary = None
    except Exception:
        for node in (temporary, control):
            if node and cmds.objExists(node):
                cmds.delete(node)
        if previous_selection:
            cmds.select(previous_selection, replace=True)
        else:
            cmds.select(clear=True)
        raise
    finally:
        cmds.undoInfo(closeChunk=True)
        
    print(f"Created '{control}' from library entry '{name}' ({len(curves)} shapes).")
    return control