# tools/box_tools.py
from fastapi import FastAPI
from pydantic import BaseModel
import Rhino, scriptcontext as sc

class BoxArgs(BaseModel):
    x: float
    y: float
    z: float

def register_tools(app: FastAPI):
    """Attach box-related routes to the given FastAPI app."""

    @app.post("/tools/create_box")
    def create_box(args: BoxArgs):
        result = {"ok": False, "id": None}
        def _add_box():
            plane = Rhino.Geometry.Plane.WorldXY
            box = Rhino.Geometry.Box(
                plane,
                Rhino.Geometry.Interval(0, args.x),
                Rhino.Geometry.Interval(0, args.y),
                Rhino.Geometry.Interval(0, args.z)
            )
            brep = box.ToBrep()
            if brep:
                obj_id = sc.doc.Objects.AddBrep(brep)
                sc.doc.Views.Redraw()
                result.update(ok=True, id=str(obj_id))
        Rhino.RhinoApp.InvokeOnUiThread(_add_box)
        return result