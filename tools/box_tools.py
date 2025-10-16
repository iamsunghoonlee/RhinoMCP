import Rhino
from fastapi import Body

def create_box(doc, x, y, z):
    # Sanitize
    x = float(x); y = float(y); z = float(z)
    if x == 0 or y == 0 or z == 0:
        return False, "All dimensions must be non-zero."
    x = abs(x); y = abs(y); z = abs(z)

    # Build a Box on WorldXY using intervals
    plane = Rhino.Geometry.Plane.WorldXY
    ix = Rhino.Geometry.Interval(0.0, x)
    iy = Rhino.Geometry.Interval(0.0, y)
    iz = Rhino.Geometry.Interval(0.0, z)
    box = Rhino.Geometry.Box(plane, ix, iy, iz)

    # Create a Brep from the box
    brep = Rhino.Geometry.Brep.CreateFromBox(box)
    if not brep:
        return False, "Brep.CreateFromBox returned None."

    # Add to document
    doc.Objects.AddBrep(brep)
    doc.Views.Redraw()
    return True, None

# def register_tools(app, ok, err):
#     @app.post("/tools/create_box")
#     def _create_box(payload: dict = Body(...)):
#         try:
#             x = float(payload.get("x", 1.0))
#             y = float(payload.get("y", 1.0))
#             z = float(payload.get("z", 1.0))
#             doc = sc.doc
#             made = create_box(doc, x, y, z)
#             if not made:
#                 return err("Failed to create box")
#             return ok({"x": x, "y": y, "z": z})
#         except Exception as e:
#             return err(e)


def register_tools(app, ok=None, err=None):
    @app.post("/tools/create_box")
    def _create_box(payload: dict = Body(...)):
        try:
            x = payload.get("x", 1.0)
            y = payload.get("y", 1.0)
            z = payload.get("z", 1.0)

            # Use ActiveDoc (scriptcontext shim isn’t required)
            doc = Rhino.RhinoDoc.ActiveDoc or Rhino.RhinoDoc.CreateHeadless(None)
            success, reason = create_box(doc, x, y, z)
            if not success:
                return (err(reason) if err else {"ok": False, "error": reason})
            return (ok({"x": x, "y": y, "z": z}) if ok else {"ok": True, "x": x, "y": y, "z": z})
        except Exception as e:
            msg = f"{type(e).__name__}: {e}"
            return (err(msg) if err else {"ok": False, "error": msg})