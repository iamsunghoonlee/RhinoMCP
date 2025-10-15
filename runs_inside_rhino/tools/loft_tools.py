# tools/loft_tools.py
from fastapi import FastAPI
from pydantic import BaseModel
import Rhino, scriptcontext as sc

class LoftArgs(BaseModel):
    width: float
    depth: float
    z0: float
    z1: float

def register_tools(app: FastAPI):
    @app.post("/tools/loft_demo")
    def loft_demo(args: LoftArgs):
        """
        Creates a loft between two rectangles at z0 and z1.
        Returns IDs of created Breps.
        """
        result = {"ok": False, "ids": []}

        def _loft():
            doc = sc.doc
            w, d, z0, z1 = args.width, args.depth, args.z0, args.z1

            def rect(z):
                pts = [
                    Rhino.Geometry.Point3d(0, 0, z),
                    Rhino.Geometry.Point3d(w, 0, z),
                    Rhino.Geometry.Point3d(w, d, z),
                    Rhino.Geometry.Point3d(0, d, z),
                    Rhino.Geometry.Point3d(0, 0, z)
                ]
                return Rhino.Geometry.Polyline(pts).ToNurbsCurve()

            c0, c1 = rect(z0), rect(z1)
            breps = Rhino.Geometry.Brep.CreateFromLoft(
                [c0, c1],
                Rhino.Geometry.Point3d.Unset,
                Rhino.Geometry.Point3d.Unset,
                Rhino.Geometry.LoftType.Normal,
                False
            )

            if breps:
                for b in breps:
                    oid = doc.Objects.AddBrep(b)
                    result["ids"].append(str(oid))
                doc.Views.Redraw()
                result["ok"] = True

        Rhino.RhinoApp.InvokeOnUiThread(_loft)
        return result
