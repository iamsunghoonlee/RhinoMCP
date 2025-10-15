# tools/brep_tools.py
import Rhino
import scriptcontext as sc

def register_tools(app):
    @app.post("/tools/boolean_union_selected")
    def boolean_union_selected():
        """
        Boolean-union all currently selected Breps in the active Rhino doc.
        Replaces the originals with the union result.
        """
        result = {"ok": False, "count": 0}

        def _union():
            doc = sc.doc
            tol = doc.ModelAbsoluteTolerance

            selected = doc.Objects.GetSelectedObjects(False, False)
            breps = [o.Geometry for o in selected if isinstance(o.Geometry, Rhino.Geometry.Brep)]

            if len(breps) < 2:
                return

            out = Rhino.Geometry.Brep.CreateBooleanUnion(breps, tol)
            if out and len(out) > 0:
                # delete originals
                for o in selected:
                    doc.Objects.Delete(o, True)
                # add result breps
                for b in out:
                    doc.Objects.AddBrep(b)
                doc.Views.Redraw()
                result.update(ok=True, count=len(out))

        Rhino.RhinoApp.InvokeOnUiThread(_union)
        return result
