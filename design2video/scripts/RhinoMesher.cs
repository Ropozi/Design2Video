// Compile against the user's installed RhinoCommon. No third-party binary is bundled.
using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using Rhino.FileIO;
using Rhino.Geometry;
using Rhino.Runtime.InProcess;

class RhinoMesher
{
    [STAThread]
    static int Main(string[] args)
    {
        string system = args[0];
        AppDomain.CurrentDomain.AssemblyResolve += (sender, e) => {
            string name = new AssemblyName(e.Name).Name;
            if (name != "RhinoCommon" && name != "Eto" && name != "Rhino.UI") return null;
            return Assembly.LoadFrom(Path.Combine(system, name + ".dll"));
        };
        try { return Run(args); }
        catch (Exception ex) { Console.Error.WriteLine(ex); return 1; }
    }

    [MethodImpl(MethodImplOptions.NoInlining)]
    static int Run(string[] args)
    {
        var wanted = new HashSet<string>(File.ReadAllLines(args[2]), StringComparer.OrdinalIgnoreCase);
        using (var core = new RhinoCore(new[] {"/nosplash", "/notemplate"}, WindowStyle.NoWindow))
        using (var doc = File3dm.Read(args[1]))
        using (var result = new File3dm())
        {
            // Rhino's speed preset can be denser than its quality preset on round parts.
            var settings = args[4] == "standard" ? MeshingParameters.Default :
                new MeshingParameters(args[4] == "fast" ? 0.05 : 0.78) {
                    SimplePlanes = true, RefineGrid = true
                };
            int count = 0;
            foreach (var obj in doc.Objects)
            {
                string id = obj.Attributes.ObjectId.ToString();
                if (!wanted.Contains(id)) continue;
                try
                {
                    using (var mesh = Tessellate(obj.Geometry, settings, args[4]))
                    {
                        if (mesh == null || mesh.Faces.Count == 0) continue;
                        mesh.Normals.ComputeNormals();
                        mesh.Compact();
                        var attr = new Rhino.DocObjects.ObjectAttributes {Name = id};
                        if (result.Objects.AddMesh(mesh, attr) != Guid.Empty) count++;
                    }
                }
                catch (Exception ex) { Console.Error.WriteLine(id + ": " + ex.Message); }
            }
            Console.WriteLine("Meshed " + count + "/" + wanted.Count);
            if (count == 0 || !result.Write(args[3], 8)) return 2;
        }
        return 0;
    }

    static Mesh Tessellate(GeometryBase geometry, MeshingParameters settings, string quality)
    {
        var brep = geometry as Brep;
        if (brep != null)
        {
            var fragments = Mesh.CreateFromBrep(brep, settings);
            if (fragments == null) return null;
            var combined = new Mesh();
            foreach (var part in fragments)
            {
                if (part == null) { combined.Dispose(); return null; }
                combined.Append(part);
                part.Dispose();
            }
            return combined;
        }
        var extrusion = geometry as Extrusion;
        if (extrusion != null) return Mesh.CreateFromExtrusion(extrusion, settings);
        var surface = geometry as Surface;
        if (surface != null) return Mesh.CreateFromSurface(surface, settings);
        var subd = geometry as SubD;
        if (subd != null) return Mesh.CreateFromSubD(subd, quality == "fast" ? 1 : quality == "fine" ? 3 : 2);
        return null;
    }
}
