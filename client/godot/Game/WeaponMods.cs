// Phase 32 weapon customization, the engine half (GDD "Weapon customization",
// C246): fitted attachment meshes on a gun model, wherever a gun is drawn —
// the first-person gun, the local body's shadow gun, other players' guns,
// the sheet doll's and the gunsmith's. Boot.Phase32 reconciles every frame:
// each gun node carries the comma list it is fitted with (FittedKey), and a
// gun whose wanted list differs is refitted, so a new gun node, a gunsmith
// change or another player's `equipped` tail all land the same way.
//
// Placement: an attachment's glb origin is its mount point and its frame is
// the gun's (-Z forward, +Y up), so its holder goes under the gun's holder
// with the transform that puts its glb frame ON the gun's socket empty
// (socket.optic / socket.muzzle / socket.under / socket.mag). Attachments
// are the gun holder's LAST children, so AssetRegistry.FindNode(gun, "sight")
// and friends still find the gun's own empties first (preorder DFS).

using System;
using System.Collections.Generic;
using Godot;
using SpaceAdventure.Net;
using Collider = SpaceAdventure.Sim.Collider;
using TerrainField = SpaceAdventure.Sim.TerrainField;
using Vec3 = SpaceAdventure.Sim.Vec3;

namespace SpaceAdventure.Game
{
    public static class WeaponMods
    {
        public static readonly StringName AttMeta = "p32_att", SlotMeta = "p32_slot";

        /// <summary>The gun empty a slot's attachment sits on (the art contract).</summary>
        public static string SocketOf(string slot) => slot switch
        {
            "optic" => "socket.optic",
            "muzzle" => "socket.muzzle",
            "underbarrel" => "socket.under",
            "magazine" => "socket.mag",
            _ => "",
        };

        /// <summary>An attachment item's slot: its def's, else read off the id (att.&lt;optic|muzzle|under|mag&gt;.*).</summary>
        public static string SlotOf(Defs defs, string id)
        {
            string s = WeaponFold.SlotOfAttachment(defs, id);
            if (s != "") return s;
            string[] p = (id ?? "").Split('.');
            return p.Length >= 2 && p[0] == "att" ? p[1] switch { "optic" => "optic", "muzzle" => "muzzle", "under" => "underbarrel", "mag" => "magazine", _ => "" } : "";
        }

        /// <summary>n's transform in ancestor's frame (works out of the tree; plain Nodes in the chain are skipped).</summary>
        public static Transform3D RelTo(Node ancestor, Node3D n)
        {
            Transform3D t = Transform3D.Identity;
            for (Node x = n; x != null && x != ancestor; x = x.GetParent())
                if (x is Node3D x3) t = x3.Transform * t;
            return t;
        }

        /// <summary>The gun's own socket for a slot (attachments carry none), or null.</summary>
        public static Node3D Socket(Node3D gun, string slot)
        {
            string name = SocketOf(slot);
            return name == "" || gun == null ? null : AssetRegistry.FindNode(gun, name);
        }

        /// <summary>The comma list a gun node is fitted with, or null when never fitted.</summary>
        public static string FittedKey(Node3D gun) => gun != null && Fits.TryGetValue(gun, out string key) ? key : null;
        private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<Node3D, string> Fits = new(); // asked of every gun in every frame

        /// <summary>The attachment holders fitted to a gun.</summary>
        public static IEnumerable<Node3D> Attachments(Node3D gun)
        {
            if (gun == null) yield break;
            foreach (Node c in gun.GetChildren())
                if (c is Node3D n && n.HasMeta(AttMeta) && !n.IsQueuedForDeletion()) yield return n;
        }

        /// <summary>The attachment holder fitted in `slot`, or null.</summary>
        public static Node3D Fitted(Node3D gun, string slot)
        {
            foreach (Node3D a in Attachments(gun)) if ((string)a.GetMeta(SlotMeta) == slot) return a;
            return null;
        }

        /// <summary>
        /// Fits `ids` (attachment item ids) on `gun`: each one's model on its
        /// slot's socket, `style` run over each new holder (layers, shadows).
        /// Nothing happens when the gun already carries exactly this list.
        /// True when it refitted. An id with no model or no socket is skipped
        /// (and logged once per gun).
        /// </summary>
        public static bool Fit(AssetRegistry assets, Defs defs, Node3D gun, IReadOnlyList<string> ids, Action<Node3D> style = null)
        {
            if (gun == null || !GodotObject.IsInstanceValid(gun) || assets == null) return false;
            string key = ids == null ? "" : string.Join(",", ids);
            if (FittedKey(gun) == key) return false;
            Refit(assets, defs, gun, ids, style, key);
            return true;
        }

        // Apart from Fit, which everybody with a gun asks in every frame.
        private static void Refit(AssetRegistry assets, Defs defs, Node3D gun, IReadOnlyList<string> ids, Action<Node3D> style, string key)
        {
            foreach (Node3D old in new List<Node3D>(Attachments(gun))) { gun.RemoveChild(old); old.QueueFree(); }
            Fits.AddOrUpdate(gun, key);
            // The gun's own sights make way for a fitted optic.
            var irons = AssetRegistry.FindNode(gun, "irons");
            if (irons != null) irons.Visible = true;
            if (ids == null) return;
            foreach (string id in ids)
            {
                string slot = SlotOf(defs, id);
                Node3D socket = Socket(gun, slot);
                string asset = defs?.ItemAsset(id) is string a && a != "" ? a : id;
                if (socket == null || !assets.Has(asset))
                {
                    GD.Print($"weaponmods: {id} has no {(socket == null ? SocketOf(slot) + " on " + gun.Name : "model")}");
                    continue;
                }
                // The attachment's glb frame (inside its holder's ModelFlip) on the socket.
                Transform3D at = RelTo(gun, socket) * new Transform3D(Frame.ModelFlip.Inverse(), Vector3.Zero);
                assets.Attach(asset, gun, att =>
                {
                    att.SetMeta(AttMeta, id);
                    att.SetMeta(SlotMeta, slot);
                    att.Transform = at;
                    if (slot == "optic" && irons != null) irons.Visible = false;
                    style?.Invoke(att);
                });
            }
        }

        /// <summary>The fitted optic's sight line (rear → objective) in the gun's own frame.</summary>
        public static bool TryOpticLine(Node3D gun, out Vector3 sightL, out Vector3 frontL)
        {
            sightL = frontL = Vector3.Zero;
            Node3D optic = Fitted(gun, "optic");
            Node3D s = optic != null ? AssetRegistry.FindNode(optic, "sight") : null, f = optic != null ? AssetRegistry.FindNode(optic, "front") : null;
            if (s == null || f == null) return false;
            sightL = RelTo(gun, s).Origin;
            frontL = RelTo(gun, f).Origin;
            return true;
        }

        /// <summary>A fitted muzzle device's new tip, or null.</summary>
        public static Node3D MuzzleTip(Node3D gun)
        {
            Node3D dev = Fitted(gun, "muzzle");
            return dev != null ? AssetRegistry.FindNode(dev, "muzzle") : null;
        }

        /// <summary>A fitted laser's emitter, or null.</summary>
        public static Node3D Beam(Node3D gun)
        {
            foreach (Node3D a in Attachments(gun))
                if (AssetRegistry.FindNode(a, "beam") is Node3D b) return b;
            return null;
        }

        /// <summary>The gun's bore direction in the world: its iron sight line (parallel to the bore), else grip → muzzle.</summary>
        public static Vector3 BoreDir(Node3D gun)
        {
            Node3D s = AssetRegistry.FindNode(gun, "sight"), f = AssetRegistry.FindNode(gun, "front");
            if (s != null && f != null && s.GlobalPosition.DistanceSquaredTo(f.GlobalPosition) > 1e-8f) return (f.GlobalPosition - s.GlobalPosition).Normalized();
            Node3D g = AssetRegistry.FindNode(gun, "grip"), m = AssetRegistry.FindNode(gun, "muzzle");
            if (g != null && m != null && g.GlobalPosition.DistanceSquaredTo(m.GlobalPosition) > 1e-8f) return (m.GlobalPosition - g.GlobalPosition).Normalized();
            return -gun.GlobalBasis.Z.Normalized();
        }

        /// <summary>Does any of these attachment ids carry a laser (effect `laser`)?</summary>
        public static bool HasLaser(Defs defs, IReadOnlyList<string> ids)
        {
            if (ids == null) return false;
            foreach (string id in ids)
                if (defs?.Item(id)?.Attach?.Effects is Dictionary<string, double> e && e.TryGetValue("laser", out double v) && v > 0) return true;
            return false;
        }

        // ---- styles: how a fitted part draws where it is fitted -------------

        /// <summary>First person: the gun's layer, the fp material, no shadow.</summary>
        public static Action<Node3D> FpStyle(uint layers) => att =>
        {
            AssetRegistry.SetLayers(att, layers);
            ViewModel.FpOverride(att);
            foreach (GeometryInstance3D g in AssetRegistry.Descendants<GeometryInstance3D>(att))
                g.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
        };

        /// <summary>The local body's gun: its shadow only.</summary>
        public static readonly Action<Node3D> ShadowStyle = att =>
        {
            foreach (GeometryInstance3D g in AssetRegistry.Descendants<GeometryInstance3D>(att))
                g.CastShadow = GeometryInstance3D.ShadowCastingSetting.ShadowsOnly;
        };

        /// <summary>Someone else's gun: drawn, casting nothing (as EntityViews.Hold draws the gun).</summary>
        public static readonly Action<Node3D> WorldStyle = att =>
        {
            foreach (GeometryInstance3D g in AssetRegistry.Descendants<GeometryInstance3D>(att))
                g.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
        };

        // ---- the laser's dot ------------------------------------------------

        /// <summary>
        /// The distance along a ray to the first thing it meets — colliders
        /// (ViewModel.Blocked's slab and sphere tests), other bodies (a 0.45 m
        /// ball at the chest) and the terrain (marched in 0.5 m steps, then
        /// bisected) — up to `reach`; +∞ when clear.
        /// </summary>
        public static float Ray(Vector3 from, Vector3 dir, float reach, Collider[] colliders, TerrainField terrain, IEnumerable<Vector3> bodies)
        {
            float best = ViewModel.Blocked(from, dir, reach, colliders, null);
            if (bodies != null)
                foreach (Vector3 c in bodies)
                {
                    Vector3 oc = from - c;
                    float b = oc.Dot(dir), cc = oc.Dot(oc) - 0.45f * 0.45f, disc = b * b - cc;
                    if (disc < 0 || cc < 0) continue; // a ray from inside a body (its own) passes out
                    float t = -b - Mathf.Sqrt(disc);
                    if (t > 0 && t < best) best = t;
                }
            if (terrain != null)
            {
                bool Under(float t) { Vec3 p = Frame.Where(from + dir * t); return terrain.SampleRadius(p.Normalized()) > p.Length; }
                float lim = Mathf.Min(best, reach);
                for (float t = 0.5f; t <= lim; t += 0.5f)
                    if (Under(t))
                    {
                        float lo = t - 0.5f, hi = t;
                        for (int i = 0; i < 8; i++) { float mid = (lo + hi) / 2; if (Under(mid)) hi = mid; else lo = mid; }
                        best = Mathf.Min(best, hi);
                        break;
                    }
            }
            return best;
        }
    }

    /// <summary>One red dot per laser in play: where each beam lands, sized to stay a few pixels at range.</summary>
    public sealed class LaserDots
    {
        public const float Reach = 80f;
        private readonly Node _parent;
        private readonly Dictionary<ulong, MeshInstance3D> _dots = new Dictionary<ulong, MeshInstance3D>();
        private readonly HashSet<ulong> _seen = new HashSet<ulong>();
        private static readonly SphereMesh Ball = new SphereMesh { Radius = 1f, Height = 2f, RadialSegments = 10, Rings = 5 };
        private static readonly StandardMaterial3D Red = new StandardMaterial3D
        {
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
            AlbedoColor = new Color(1f, 0.08f, 0.05f),
            NoDepthTest = false,
        };

        public LaserDots(Node parent) { _parent = parent; }

        /// <summary>The last frame's dot positions (the rig and selftest read them).</summary>
        public readonly List<Vector3> Last = new List<Vector3>();

        /// <summary>Draw this frame's dots: (beam node, bore direction, the shooter's own body centre or null).</summary>
        public void Update(IEnumerable<(Node3D beam, Vector3 dir, Vector3 eye)> lasers, Func<Vector3, Vector3, float> ray)
        {
            _seen.Clear();
            Last.Clear();
            foreach (var (beam, dir, eye) in lasers)
            {
                if (beam == null || !GodotObject.IsInstanceValid(beam) || !beam.IsInsideTree()) continue;
                ulong k = beam.GetInstanceId();
                Vector3 from = beam.GlobalPosition;
                float d = ray(from, dir);
                if (!_dots.TryGetValue(k, out MeshInstance3D dot) || !GodotObject.IsInstanceValid(dot))
                {
                    dot = new MeshInstance3D { Name = "laser-dot", Mesh = Ball, MaterialOverride = Red, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off };
                    _parent.AddChild(dot);
                    _dots[k] = dot;
                }
                _seen.Add(k);
                if (float.IsInfinity(d) || d > LaserDots.Reach) { dot.Visible = false; continue; }
                Vector3 at = from + dir * Mathf.Max(0f, d - 0.03f);
                dot.Visible = true;
                dot.GlobalPosition = at;
                // A few pixels wherever it lands: ~3.5 mrad of whoever looks at it, never under 1.5 cm.
                float view = eye.DistanceTo(at);
                dot.Scale = Vector3.One * Mathf.Max(0.015f, view * 0.0035f);
                Last.Add(at);
            }
            foreach (ulong k in new List<ulong>(_dots.Keys))
                if (!_seen.Contains(k)) { if (GodotObject.IsInstanceValid(_dots[k])) _dots[k].QueueFree(); _dots.Remove(k); }
        }
    }
}
