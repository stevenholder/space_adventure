using Godot;

namespace SpaceAdventure.Game;

/// A depth-tested silhouette for solid props. Hide the returned child to
/// disable just the cue. The object's original material stays untouched.
internal static class InteractionOutline
{
    public static MeshInstance3D Attach(MeshInstance3D source, float width = .005f, bool outlineBounds = false)
    {
        var bounds = source.Mesh.GetAabb();
        var size = bounds.Size;
        var scale = Vector3.One + new Vector3(
            2 * width / Mathf.Max(size.X, .01f),
            2 * width / Mathf.Max(size.Y, .01f),
            2 * width / Mathf.Max(size.Z, .01f));
        // Raised details on a flat panel would fill its face with overlapping
        // shells. Use a single back face behind the panel instead.
        var shell = new MeshInstance3D {
            Name = "InteractionOutline", Mesh = outlineBounds ? new Godot.BoxMesh { Size = size } : source.Mesh, Scale = scale,
            Position = outlineBounds ? bounds.GetCenter() : bounds.GetCenter() * (Vector3.One - scale),
            Layers = source.Layers,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            MaterialOverride = new StandardMaterial3D {
                CullMode = BaseMaterial3D.CullModeEnum.Front,
                ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
                AlbedoColor = new Color("53dfcc")
            }
        };
        source.AddChild(shell);
        return shell;
    }
}
