import maya.cmds as cmds

from pipe.library.utilities.ds_maya_utils import get_centroid

def run():
    centroid = get_centroid(cmds.ls(selection=True, flatten=True))
    if centroid is None:
        return
    cmds.select(clear=True)  # so the joint isn't parented under the selection
    cmds.joint(radius=5.0, position=centroid)



