# tools/view_tools.py
import Rhino, scriptcontext as sc

def register_tools(app):
    @app.post("/tools/make2d_current_view")
    def make2d_current_view():
        """
        Generates Make2D from the current active view.
        Adds resulting curves to the document.
        """
        result = {"ok": False, "count": 0}

        def _make2d():
            doc = sc.doc
            view = doc.Views.ActiveView
            if not view:
                return
            vp = view.ActiveViewport
            tol = doc.ModelAbsoluteTolerance

            hld = Rhino.Geometry.HiddenLineDrawing.Create(
                [obj for obj in doc.Objects],
                vp,
                tol,
                False,
                True
            )
            if not hld:
                return

            curves = []
            for crv_group in hld.DuplicatedCurves():
                for seg in crv_group:
                    oid = doc.Objects.AddCurve(seg)
                    curves.append(oid)

            doc.Views.Redraw()
            result.update(ok=True, count=len(curves))

        Rhino.RhinoApp.InvokeOnUiThread(_make2d)
        return result
