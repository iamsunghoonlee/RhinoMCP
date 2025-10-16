# tools/brep_tools.py
import Rhino

def boolean_union_selected(doc):
    tol = doc.ModelAbsoluteTolerance
    selected = doc.Objects.GetSelectedObjects(False, False)
    breps = [o.Geometry for o in selected if isinstance(o.Geometry, Rhino.Geometry.Brep)]
    if len(breps) < 2:
        return {"changed": False, "reason": "Need >= 2 selected breps"}
    out = Rhino.Geometry.Brep.CreateBooleanUnion(breps, tol)
    if not out:
        return {"changed": False, "reason": "Union failed"}
    # delete originals
    for o in selected:
        doc.Objects.Delete(o, True)
    # add results
    ids = []
    for b in out:
        ids.append(doc.Objects.AddBrep(b))
    doc.Views.Redraw()
    return {"changed": True, "count": len(ids), "ids": [str(i) for i in ids]}

def register_tools(app, ok, err):
    @app.post("/tools/boolean_union_selected")
    def _boolean_union_selected():
        try:
            doc = doc = Rhino.RhinoDoc.ActiveDoc
            result = boolean_union_selected(doc)
            return ok(result)
        except Exception as e:
            return err(e)