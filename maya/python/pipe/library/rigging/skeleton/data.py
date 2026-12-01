import uuid
from copy import deepcopy

DEFAULT_MIRROR_SETTINGS = {
    "axis": "X",
    "plane_offset": 0.0,
    "direction": "Left → Right",
    "tolerance": 0.001,
    "left_token": "_l",
    "right_token": "_r",
}

class JointData:

    AXES = ('X', 'Y', 'Z', '-X', '-Y', '-Z')

    def __init__(self, name, parent=None, uid=None, primary_axis='X', secondary_axis='Y', orient_to_child=False, position=None, rotation=None, planarize=False, mirror_of=None):
        self.uid = uid or str(uuid.uuid4())
        self.name = name
        self.parent = parent
        # World-space placement; the skeleton builds exactly here.
        self.position = list(position) if position is not None else None
        # World-space XYZ degrees, baked into the built joint's jointOrient.
        self.rotation = list(rotation) if rotation is not None else None
        self.set_orientation(primary_axis, secondary_axis)
        self.orient_to_child = bool(orient_to_child)
        self.mirror_of = mirror_of
        self.planarize = bool(planarize)


    def set_orientation(self, primary_axis, secondary_axis):
        """Store distinct local axes; this does not change a Maya scene node."""
        if primary_axis not in self.AXES or secondary_axis not in self.AXES:
            raise ValueError('Orientation axes must be a valid axis.')
        if primary_axis.lstrip('-') == secondary_axis.lstrip('-'):
            raise ValueError('Primary and secondary axes must be different.')
        self.primary_axis = primary_axis
        self.secondary_axis = secondary_axis

    @staticmethod
    def validate_name(name, all_joint_names=None):
        """Return the reason a name is unusable, or "" if it is valid.

        Single source of truth for joint naming rules, shared by the model's
        own guard and by the UI's feedback, so the two cannot drift apart.
        """
        if not name or not name.strip():
            return "Joint name cannot be empty."
        if all_joint_names is not None and name in all_joint_names:
            return "Another joint already uses this name."
        return ""

    def rename(self, name, all_joint_names=None):
        """Rename the joint. Returns False if the name was rejected."""
        if JointData.validate_name(name, all_joint_names):
            return False
        self.name = name
        return True

    def set_position(self, position):
        self.position = list(position)

    def set_rotation(self, rotation):
        self.rotation = list(rotation)

    def to_dict(self):
        return {
            "uid": self.uid,
            "name": self.name,
            "parent": self.parent,
            "position": self.position,
            "rotation": self.rotation,
            "primary_axis": self.primary_axis,
            "secondary_axis": self.secondary_axis,
            "orient_to_child": self.orient_to_child,
            "planarize": self.planarize,
            "mirror_of": self.mirror_of,
        }

    def from_dict(data):
        # Legacy "vertex_ids" keys are ignored; joints are placed by position only.
        return JointData(
            name=data["name"],
            parent=data.get("parent"),
            uid=data.get("uid"),
            primary_axis=data.get("primary_axis", "X"),
            secondary_axis=data.get("secondary_axis", "Y"),
            # Schema 6 and earlier stored this as "orient_to_world".
            orient_to_child=data.get("orient_to_child", data.get("orient_to_world", False)),
            position=data.get("position"),
            rotation=data.get("rotation"),
            planarize=data.get("planarize", False),
            mirror_of=data.get("mirror_of"),
        )


class RegionData:

    def __init__(self, name, uid=None):
        self.uid = uid or str(uuid.uuid4())
        self.name = name
        self.joints = []
        self.rig_guide = {'rig_type': None, 'builder_id': None, 'parameters': {}}
        self.mirror_of = None

    def add_joint(self, name):
        joint = JointData(name)
        self.joints.append(joint)
        return joint

    def remove_joint(self, joint):
        if joint in self.joints:
            self.joints.remove(joint)

    def rename(self, name):
        self.name = name

    def to_dict(self):
        return {
            "uid": self.uid,
            "name": self.name,
            "joints": [joint.to_dict() for joint in self.joints],
            "rig_guide": deepcopy(self.rig_guide),
            "mirror_of": self.mirror_of,
        }

    def from_dict(data):
        region = RegionData(name=data["name"], uid=data.get("uid"))
        region.rig_guide = deepcopy(data.get("rig_guide", region.rig_guide))
        region.mirror_of = data.get("mirror_of")
        for joint_data in data.get("joints", []):
            region.joints.append(JointData.from_dict(joint_data))
        return region


class SkeletonData:

    SCHEMA_VERSION = 7

    def __init__(self, mesh=None):
        self.mesh = mesh
        self.mirror_settings = dict(DEFAULT_MIRROR_SETTINGS)
        # Default on while the skeleton builder is being finished; rig
        # configuration is authored but not yet consumed by a builder.
        self.build_skeleton_only = True
        self.regions = []

    def add_region(self, name):
        region = RegionData(name)
        self.regions.append(region)
        return region

    def remove_region(self, region):
        if region in self.regions:
            self.regions.remove(region)

    def joints(self):
        """Iterate every joint in the mapping, across all regions."""
        for region in self.regions:
            for joint in region.joints:
                yield joint

    def all_joint_names(self, exclude=None):
        """Return a set of all joint names, optionally excluding one JointData."""
        return {
            joint.name for joint in self.joints()
            if joint is not exclude
        }

    def all_region_names(self, exclude=None):
        """Return a set of all region names, optionally excluding one RegionData."""
        return {
            region.name for region in self.regions
            if region is not exclude
        }

    def find_joint(self, name):
        for joint in self.joints():
            if joint.name == name:
                return joint
        return None

    def find_joint_by_uid(self, uid):
        for joint in self.joints():
            if joint.uid == uid:
                return joint
        return None
    
    def parent_order(self):
        joints = {j.uid: j for j in self.joints()}          # index once, not per-lookup
        skeleton_hier = {}
        for joint in joints.values():
            skeleton_hier[(joint.uid, joint)] = (joint.parent, joints.get(joint.parent))
        return skeleton_hier


    def to_dict(self):
        return {
            "schema_version": self.SCHEMA_VERSION,
            "tool": "skeleton_mapper",
            "mesh": self.mesh,
            "build_skeleton_only": self.build_skeleton_only,
            "regions": [region.to_dict() for region in self.regions],
        }

    def from_dict(data):
        skeleton = SkeletonData(mesh=data.get("mesh"))
        skeleton.build_skeleton_only = data.get("build_skeleton_only", True) is True
        skeleton.mirror_settings.update({key: value for key, value in data.get("mirror_settings", {}).itmes() if key in DEFAULT_MIRROR_SETTINGS})
        for region_data in data.get("regions", []):
            skeleton.regions.append(RegionData.from_dict(region_data))
        return skeleton
