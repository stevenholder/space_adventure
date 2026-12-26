// The first-person view: what you see of yourself.
//
// Two instances of the same body, on purpose.
//
// THE FIRST-PERSON ARMS are a second `char.player` hung under the camera with
// its eye (0, 1.70, 0 in body space) on the camera and its forward down the
// camera's −Z. Only its `arms` mesh is drawn (body and head hidden), on the
// rig layer, lit by the rig light alone (Boot), casting no shadow. Under it
// one static `fp_*` pose per state (FirstPersonAnim) gives the shoulders,
// elbows and fingers; the hands are always on IK (HandIk). Everything held is
// weapon-first (Phase 27): a gun or a blade is posed by code in camera space
// (PoseWeapon / PoseBlade) with the hands on its `grip` and `fore`; a reload
// and a swing are authored curves (ReloadPath, SwingTable; task 4) and empty
// hands are two fists on camera-space targets (PoseFists). The weapon is the
// same model, grip and muzzle other players see. Worn armor
// that covers the arms (sleeves, gloves) is dressed on it too, so what you
// wear is what you see. Sway, bob and the weapon's kick move the arms
// about the EYE. The view's own recoil is FpsController's (Phase 28: each
// shot turns the real pitch/yaw, which `fire` sends, and settles back after);
// nothing here moves the camera.
// A wall closer than the rifle lowers it (fp_lower) instead of clipping it.
//
// THE BODY is the opposite: a real object at the player's feet on the normal
// layer, so looking down shows your torso and legs where they are and other
// players see exactly the same model. Its capped `torso`, its `legs` and the
// armor worn on chest/back/legs/feet draw with the NEAR-CUT material (real
// depth and sun, dissolved within NearCut of the eye) and cast nothing;
// shadows-only twins of them, plus the shadows-only head, hair, arms,
// `chest`, gloves and held weapon, cast the whole-figure ground shadow
// (GDD "First-person body, in the world").

using System;
using System.Collections.Generic;
using Godot;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public sealed class ViewModel
    {
        // Framing pass (2026-12-19): with the gun this big the old sway (0.9
        // deg per mouse PIXEL PER FRAME, unclamped: a brisk turn swung it
        // 10-20 deg, and more the higher the frame rate) and bob (1 cm) read
        // as a swing. Now: a lag of SwayPerPxS deg per mouse px/s, capped at
        // SwayMax, eased in and out; the walk bob 6 mm.
        private const float SwayPerPxS = 0.004f;  // deg per mouse px/s: 500 px/s (a brisk turn) -> 2 deg
        private const float SwayMax = 2.5f;       // deg, either axis
        private const float SwaySmoothing = 10f;
        private const float BobSpeed = 9f;
        private const float BobAmount = 0.006f;

        public const float BaseFov = 60f;
        public const float AdsFov = 45f;
        private const float AdsSway = 0.3f;       // sway and bob while aiming
        public const float LowerAt = 1.0f;        // obstruction closer than this lowers the rifle
        public const float RaiseAt = 1.25f;       // and it comes up again past this
        public const float Reach = 1.3f;          // how far ahead Blocked looks
        private const float KickMetres = 0.025f;  // recoil: the arms come back...
        private const float KickPitchDeg = 2.0f;  // ...and the muzzle climbs
        // TUNING (pose anatomy pass): SA_VM_<name> overrides, for the rig only.
        internal static float T(string k, float d) { string e = OS.GetEnvironment("SA_VM_" + k); return e != "" ? float.Parse(e, System.Globalization.CultureInfo.InvariantCulture) : d; }
        internal static Vector3 TV(string k, Vector3 d)
        {
            string e = OS.GetEnvironment("SA_VM_" + k);
            if (e == "") return d;
            string[] p = e.Split(',');
            float F(int i) => float.Parse(p[i], System.Globalization.CultureInfo.InvariantCulture);
            return new Vector3(F(0), F(1), F(2));
        }
        private const float SightAboveGrip = 0.095f; // rear-sight notch over the grip node (gun_holds.py)
        // Camera-space target for a gun's rear sight at the hip (+Y up, +X right).
        // Framing pass (2026-12-19): long guns big in the lower right, the
        // receiver's left flank to the eye (PlanetSide's hip framing); the
        // pistol two-handed, centred-right and up, both hands in view.
        private static readonly Vector3 HoldSight = TV("HoldSight", new Vector3(0.20f, -0.075f, 0f)), HoldSightPistol = TV("HoldSightPistol", new Vector3(0.11f, -0.02f, 0f));
        // A gun's hip depth for that sight. Pose anatomy pass: rifle sight
        // (0.18, -0.04) at 0.30 -> (0.17, -0.075) at 0.36 and the eye 0.24 ->
        // 0.325 behind the sight aimed: the grip was 17 cm ahead of the eye and
        // above the shoulder, the firing wrist bent 55-80 and the forearm
        // rolled 60-110; now 33-39 / 25 / 53 (human.py FP_HOLD, FP_ADS).
        // Arms pass 4 (2026-12-20, vs PlanetSide 2): rifle (0.22, -0.075) at
        // 0.58 -> (0.20, -0.075) at 0.52: the hip gun spans 0.33 of the width
        // (was 0.29), near top 0.61, the firing fist's top still in frame.
        // Lowered 20/26/0 -> 28/30/-0.05 (gun in the lower third, muzzle down
        // left); sprint 13/32/24/+0.01 -> 18/16/24/-0.03 (across the lower
        // right, canted, off the centre).
        // Arms pass 3 (free shoulders): rifle (0.22, -0.075) at 0.58, so the
        // firing fist sits at ~0.9 of the screen's height, not under the
        // edge; pistol (0.11, -0.02) at 0.55, both hands in the frame.
        private static readonly float HoldDepthRifle = T("HoldDepthRifle", 0.52f), HoldDepthPistol = T("HoldDepthPistol", 0.55f);
        // Hip cant (deg, + = top to the right): turns the gun's left flank up to the eye.
        private static readonly float HipCantRifle = T("HipCantRifle", 4f), HipCantPistol = T("HipCantPistol", 4f);
        // Hip pitch (deg, + = muzzle down off the line to the crosshair). 0: a
        // hip gun points where it shoots. It was 7 on the long guns, to lie
        // flatter in the frame, and read as aimed at the ground.
        private static readonly float HipPitchRifle = T("HipPitchRifle", 0f), HipPitchPistol = T("HipPitchPistol", 0f);
        // HandIk.Straight for guns: elbows toward the line that leaves the wrists straight.
        // Pose anatomy pass: the elbow search weighs the forearm's roll and each
        // way the wrist turns against the human limits (HandIk.AnatCost), so
        // blades use it too -- their old pole (out to the side, under the
        // guard) wound the forearms 140-180 degrees -- and the pistol all the way.
        private const float GunElbowStraight = 1f, PistolElbowStraight = 1f, BladeElbowStraight = 1f;
        // Aimed: eye to rear sight -- a shouldered long gun, a pistol at arm's length.
        private static readonly float SightDistanceRifle = T("SightDistanceRifle", 0.325f), SightDistancePistol = T("SightDistancePistol", 0.42f);
        // Hip fire: the bore converges on the crosshair this far out.
        private const float Converge = 15f;
        // Lowered (a wall ahead): the hip pose turned down and left about its
        // grip. Framing pass: the hip gun now sits high and near, so turned
        // about its rear sight (as before) the stock swung UP into the view
        // as a slab; about the grip the muzzle drops and the stock stays down.
        private static readonly float LowerPitchDeg = T("LowerPitchDeg", 28f), LowerYawDeg = T("LowerYawDeg", 30f), LowerLift = T("LowerLift", -0.05f);
        // Sprinting (Phase 28): the hip pose turned across the body, canted
        // and down, about the same grip -- the barrel still in view.
        private static readonly float SprintPitchDeg = T("SprintPitchDeg", 18f), SprintYawDeg = T("SprintYawDeg", 16f), SprintRollDeg = T("SprintRollDeg", 24f), SprintLift = T("SprintLift", -0.03f);
        // The pistol's pair, about its grip now (arms pass 3: with free
        // shoulders the wrists stay within 25 of straight): lowered 22 down,
        // 10 left, dropped 4 cm; sprint 25 down, 15 across, canted 10,
        // dropped 5 cm. (Was 15/25/+3.5 and 12/22/16/+4.5 about the sight.)
        private static readonly float PLowerPitchDeg = T("PLowerPitchDeg", 22f), PLowerYawDeg = T("PLowerYawDeg", 10f), PLowerLift = T("PLowerLift", -0.04f);
        private static readonly float PSprintPitchDeg = T("PSprintPitchDeg", 25f), PSprintYawDeg = T("PSprintYawDeg", 15f), PSprintRollDeg = T("PSprintRollDeg", 10f), PSprintLift = T("PSprintLift", -0.05f);
        // Empty hands (task 4): each fist's palm mount, camera space (x right,
        // y up, -z ahead), right a little forward of the left; low in the frame.
        private static readonly Vector3 FistR = new Vector3(0.17f, -0.17f, -0.42f), FistL = new Vector3(-0.15f, -0.19f, -0.38f);

        // ---- arms pass 3 (2026-12-20): free first-person shoulders ----------
        // The first-person arms are a viewmodel: their shoulders are put where
        // the hands and forearms look right, not where a torso at the camera
        // would have them (the torso is never drawn). One point per side, per
        // hold and state, camera space (x right, y up, z AHEAD of the eye),
        // eased by the same weights as the weapon's pose (HandIk.ShoulderAt
        // moves the clavicle there). Read off HandIk.IdealShoulder -- the
        // shoulder that leaves the wrist at a power grip's neutral -- and kept
        // out of the view: the upper arm's end never shows, the arms leave
        // through the bottom and side edges. SA_VM_Sh_<hold>_<state>_<R|L>
        // overrides one (rig tuning only).
        private enum Pose { Hip, Ads, Low, Sprint, Reload }
        private static readonly Dictionary<string, Vector3[]> ShoulderTable = new Dictionary<string, Vector3[]>
        {
            //                 hip R / L                                  ads R / L                                  lowered R / L                              sprint R / L                               reload R / L
            ["rifle"] = Sh("rifle", (0.25f, -0.12f, -0.01f), (-0.16f, -0.49f, 0.47f), (0.06f, -0.10f, -0.26f), (-0.35f, -0.44f, 0.26f), (0.55f, -0.11f, -0.08f), (-0.12f, -0.40f, 0.21f), (0.60f, -0.15f, -0.06f), (-0.14f, -0.29f, 0.14f), (0.25f, -0.12f, -0.01f), (-0.16f, -0.49f, 0.47f)),
            ["pistol"] = Sh("pistol", (0.17f, -0.22f, -0.06f), (-0.20f, -0.19f, 0.04f), (0.07f, -0.19f, -0.26f), (-0.31f, -0.20f, -0.14f), (0.24f, -0.10f, -0.25f), (-0.16f, -0.10f, -0.20f), (0.26f, -0.12f, -0.24f), (-0.11f, -0.13f, -0.22f), (0.17f, -0.22f, -0.06f), (-0.20f, -0.19f, 0.04f)),
            ["melee"] = Sh("melee", (0.31f, -0.15f, -0.09f), (-0.19f, -0.29f, 0f), (0.31f, -0.15f, -0.09f), (-0.19f, -0.29f, 0f), (0.38f, -0.12f, -0.03f), (-0.19f, -0.29f, 0f), (0.23f, -0.29f, 0.02f), (-0.19f, -0.29f, 0f), (0.31f, -0.15f, -0.09f), (-0.19f, -0.29f, 0f)),
            ["melee2h"] = Sh("melee2h", (0.46f, -0.12f, -0.04f), (-0.29f, -0.30f, 0.15f), (0.46f, -0.12f, -0.04f), (-0.29f, -0.30f, 0.15f), (0.39f, -0.10f, -0.04f), (-0.33f, -0.38f, 0.18f), (0.21f, -0.24f, 0.05f), (-0.20f, -0.34f, 0.05f), (0.46f, -0.12f, -0.04f), (-0.29f, -0.30f, 0.15f)),
            ["fists"] = Sh("fists", (0.19f, -0.29f, 0f), (-0.19f, -0.29f, 0f), (0.19f, -0.29f, 0f), (-0.19f, -0.29f, 0f), (0.19f, -0.29f, 0f), (-0.19f, -0.29f, 0f), (0.19f, -0.29f, 0f), (-0.19f, -0.29f, 0f), (0.19f, -0.29f, 0f), (-0.19f, -0.29f, 0f)),
        };
        private static Vector3[] Sh(string hold, params (float x, float y, float z)[] v)
        {
            var o = new Vector3[v.Length];
            for (int i = 0; i < v.Length; i++)
                o[i] = TV($"Sh_{hold}_{(Pose)(i / 2)}_{(i % 2 == 0 ? "R" : "L")}", new Vector3(v[i].x, v[i].y, v[i].z));
            return o;
        }
        /// <summary>The curves' automatic shoulders (HandIk.AutoW): 1 on, 0 off (rig tuning).</summary>
        private static readonly float AutoShoulders = T("AutoShoulders", 1f);
        /// <summary>0: the clip's shoulders (the old way); 1: the authored ones.</summary>
        private static readonly float ShoulderFree = T("ShoulderFree", 1f);
        private string HoldName => _barHeld ? "melee2h" : _kind == HoldKind.Fists ? "fists" : _cls == "_pistol" ? "pistol" : _cls == "_melee2h" ? "melee2h" : _cls.StartsWith("_melee") ? "melee" : "rifle";

        /// <summary>This frame's shoulder (side 0 right, 1 left), camera space with z ahead, eased over the pose weights.</summary>
        private Vector3 ShoulderFor(int side)
        {
            Vector3[] t = ShoulderTable[HoldName];
            Vector3 S(Pose p) => t[(int)p * 2 + side];
            Vector3 v = S(Pose.Hip).Lerp(S(Pose.Ads), Ease(_adsW)).Lerp(S(Pose.Low), Ease(_lowW)).Lerp(S(Pose.Sprint), Ease(_sprW));
            float ru = _kind == HoldKind.Gun ? ReloadU() : -1f;
            if (ru >= 0f) v = v.Lerp(S(Pose.Reload), Ease(Mathf.Clamp(Mathf.Min(ru / 0.12f, (1f - ru) / 0.11f), 0f, 1f)));
            return v;
        }

        /// <summary>
        /// What a shoulder (and its elbow) at these world points costs the
        /// view (arms pass 3; HandIk.BestShoulder, HandIk.Place): drawn to
        /// a natural spot under and beside the eye, never at or above eye
        /// level less 10 cm, never inside the view (its upper arm would end
        /// in the frame), shoulder and elbow kept clear of the lens.
        /// </summary>
        private float ShoulderPlace(int side, Vector3 sw, Vector3 ew)
        {
            Transform3D ei = _eye.GlobalTransform.AffineInverse();
            Vector3 s = ei * sw, e = ei * ew;
            s.Z = -s.Z; e.Z = -e.Z;
            var pref = new Vector3(side == 0 ? 0.20f : -0.20f, -0.30f, 0.05f);
            float cost = BsPref * s.DistanceTo(pref);
            if (s.Y > -0.10f) cost += (s.Y + 0.10f) * 400f;
            if (s.Length() < 0.25f) cost += (0.25f - s.Length()) * 600f;
            if (InView(sw)) cost += 150f;
            if (InView(ew)) cost += BsElbow;
            if (e.Length() < 0.2f) cost += (0.2f - e.Length()) * 600f;
            return cost;
        }
        private static readonly float BsPref = T("BsPref", 25f), BsElbow = T("BsElbow", 15f);

        /// <summary>0..1 over a curve running from u 0 to 1: in by `a`, out over the last `b`.</summary>
        private static float Window(float u, float a, float b) => u < 0f ? 0f : Ease(Mathf.Clamp(Mathf.Min(u / a, (1f - u) / b), 0f, 1f));

        private void PlaceShoulders(Vector2 sway, Vector3 bob)
        {
            if (_fpIk == null) return;
            // The curves (reload: the left arm; a swing: both) follow the
            // automatic shoulder (HandIk.AutoW) inside their window.
            _fpIk.Place ??= ShoulderPlace;
            _fpIk.AutoPole = _kind == HoldKind.Gun;
            _fpIk.AutoFlexR = _kind == HoldKind.Gun ? -20f : 0f;
            _fpIk.AutoDevR = _kind == HoldKind.Gun ? -8f : 0f;
            float ru = _kind == HoldKind.Gun ? ReloadU() : -1f, su = _kind == HoldKind.Blade ? SwingU() : -1f;
            float auto = AutoShoulders > 0f ? AutoShoulders : 0f;
            // Sprint and lowered too: their arms differ most between bodies
            // (char.ubc's left wrist went 36 ulnar on the authored sprint).
            float away = Mathf.Max(Ease(_sprW), Ease(_lowW));
            _fpIk.AutoW[1] = auto * Mathf.Max(away, Mathf.Max(Window(ru, 0.10f, 0.12f), Window(su, 0.06f, 0.2f)));
            _fpIk.AutoW[0] = auto * Mathf.Max(away, Window(su, 0.06f, 0.2f));
            bool strike = _barHeld && _barWork == BarWork.Strike;
            if (_barHeld) { _fpIk.AutoW[0] = auto; _fpIk.AutoW[1] = strike ? 0f : auto; }
            var t = new Transform3D(SwayBasis(sway, 0f), bob);
            for (int s = 0; s < 2; s++)
            {
                if (ShoulderFree <= 0f || _kind == HoldKind.None) { _fpIk.ShoulderAt[s] = null; continue; }
                if (strike && s == 1)
                {
                    // The overhand left reaches across from its own side, the elbow hanging under the wrist.
                    _fpIk.ShoulderAt[1] = _eye.GlobalTransform * (t * StrikeShoulderL);
                    _fpIk.Pole[1] = _eye.GlobalTransform * (t * StrikeElbowL);
                    continue;
                }
                Vector3 c = ShoulderFor(s);
                _fpIk.ShoulderAt[s] = _eye.GlobalTransform * (t * new Vector3(c.X, c.Y, -c.Z));
            }
        }

        /// <summary>
        /// The shared vertex-colour shading, with the depth squeezed into the
        /// nearest 2 % of the range: the first-person arms and rifle always
        /// draw in front of the world -- your own chest included, which sits
        /// nearer the eye than the rifle when you look down -- but still sort
        /// correctly against each other. The one-camera way to do what a
        /// second, depth-cleared camera would (a SubViewport overlay renders
        /// unlit under gl_compatibility). Godot 4.7 uses REVERSED depth even in
        /// the compatibility renderer: +1 is near (the −1-near form made the
        /// whole set vanish behind the far plane).
        /// </summary>
        public static readonly ShaderMaterial FpMaterial = new ShaderMaterial
        {
            Shader = Look.Shader(@"shader_type spatial;
render_mode specular_disabled;
void vertex() {
    POSITION = PROJECTION_MATRIX * MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
    POSITION.z = (1.0 - (1.0 - POSITION.z / POSITION.w) * 0.02) * POSITION.w;
}
void fragment() {
    ALBEDO = COLOR.rgb;
    ROUGHNESS = 1.0;
    METALLIC = 0.0;
}"),
        };

        /// <summary>
        /// The same depth squeeze for a real (pbr) material: albedo (and its
        /// texture), normal map, roughness and metallic copied off the
        /// imported material.
        /// </summary>
        private static readonly Shader FpPbrShader = new Shader { Code = @"shader_type spatial;
uniform vec4 albedo : source_color = vec4(1.0);
uniform float roughness = 0.6;
uniform float metallic = 0.0;
uniform sampler2D albedo_tex : source_color, hint_default_white, filter_linear_mipmap, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform float normal_scale = 0.0;
uniform sampler2D rough_tex : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform sampler2D metal_tex : hint_default_white, filter_linear_mipmap, repeat_enable;
uniform vec4 rough_ch = vec4(0.0, 1.0, 0.0, 0.0);
uniform vec4 metal_ch = vec4(0.0, 0.0, 1.0, 0.0);
uniform vec3 glow : source_color = vec3(0.0);
uniform sampler2D glow_tex : source_color, hint_default_white, filter_linear_mipmap, repeat_enable;
uniform float glow_energy = 1.0;
void vertex() {
    POSITION = PROJECTION_MATRIX * MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
    POSITION.z = (1.0 - (1.0 - POSITION.z / POSITION.w) * 0.02) * POSITION.w;
}
void fragment() {
    ALBEDO = albedo.rgb * texture(albedo_tex, UV).rgb;
    NORMAL_MAP = texture(normal_tex, UV).rgb;
    NORMAL_MAP_DEPTH = normal_scale;
    ROUGHNESS = roughness * dot(texture(rough_tex, UV), rough_ch);
    METALLIC = metallic * dot(texture(metal_tex, UV), metal_ch);
    EMISSION = glow * texture(glow_tex, UV).rgb * glow_energy;
}" };

        // m: enough that the eye is always inside a first-person mesh's bounds, so
        // it is never culled. No more: gl_compatibility lights an object with its
        // first 8 lamps, and at 16 km every lamp in town came before the arms' own.
        private const float FpCullMargin = 3f;
        private const float BakedTone = .6f;

        /// <summary>The weights that read one channel of a packed map (grey reads red).</summary>
        private static Vector4 Channel(BaseMaterial3D.TextureChannel c) => c switch
        {
            BaseMaterial3D.TextureChannel.Green => new Vector4(0, 1, 0, 0),
            BaseMaterial3D.TextureChannel.Blue => new Vector4(0, 0, 1, 0),
            BaseMaterial3D.TextureChannel.Alpha => new Vector4(0, 0, 0, 1),
            _ => new Vector4(1, 0, 0, 0),
        };

        private static readonly Dictionary<Material, Material> FpCopies = new Dictionary<Material, Material>();

        /// <summary>
        /// Every surface under `root` draws with its first-person twin: the
        /// vertex-colour FpMaterial for baked models, a per-material copy of
        /// the depth-squeezed shader for pbr ones.
        /// </summary>
        public static void FpOverride(Node root)
        {
            foreach (MeshInstance3D mi in AssetRegistry.Descendants<MeshInstance3D>(root))
            {
                if (mi.Mesh == null) continue;
                // Never frustum-culled: a skinned mesh is culled by bounds
                // that do not follow the pose, and arms posed up into the view
                // from shoulders under it vanished whole on some bodies (the
                // Colonist F unarmed, 2026-11-14) -- "the arms disappear".
                mi.ExtraCullMargin = FpCullMargin;
                for (int i = 0; i < mi.Mesh.GetSurfaceCount(); i++)
                {
                    Material src = mi.GetActiveMaterial(i);
                    Material fp = FpMaterial;
                    if (src is BaseMaterial3D bm && !bm.VertexColorUseAsAlbedo)
                    {
                        if (!FpCopies.TryGetValue(src, out fp))
                        {
                            var sm = new ShaderMaterial { Shader = FpPbrShader };
                            // The eye light sits just above the bare knuckles.
                            // Keep their highlights in range without dimming weapons.
                            var albedo = bm.AlbedoColor;
                            if (mi.Name == "arms" && bm.ResourceName == "skin" && root.HasMeta("asset")
                                && ((string)root.GetMeta("asset") is "char.player" or "char.player.f"))
                                albedo = new Color(albedo.R * .61f, albedo.G * .61f, albedo.B * .61f, albedo.A);
                            // A baked item is painted for daylight; that light at 40 cm bleached it.
                            else if (bm.RoughnessTexture != null && bm.MetallicTexture != null)
                                albedo = new Color(albedo.R * BakedTone, albedo.G * BakedTone, albedo.B * BakedTone, albedo.A);
                            sm.SetShaderParameter("albedo", albedo);
                            sm.SetShaderParameter("roughness", bm.Roughness);
                            sm.SetShaderParameter("metallic", bm.Metallic);
                            if (bm.AlbedoTexture != null) sm.SetShaderParameter("albedo_tex", bm.AlbedoTexture);
                            if (bm.NormalEnabled && bm.NormalTexture != null)
                            {
                                sm.SetShaderParameter("normal_tex", bm.NormalTexture);
                                sm.SetShaderParameter("normal_scale", bm.NormalScale);
                            }
                            // A baked item (art/tools/bpy/bake_item.py) carries its metal, wear and lamps in maps.
                            if (bm.RoughnessTexture != null)
                            {
                                sm.SetShaderParameter("rough_tex", bm.RoughnessTexture);
                                sm.SetShaderParameter("rough_ch", Channel(bm.RoughnessTextureChannel));
                            }
                            if (bm.MetallicTexture != null)
                            {
                                sm.SetShaderParameter("metal_tex", bm.MetallicTexture);
                                sm.SetShaderParameter("metal_ch", Channel(bm.MetallicTextureChannel));
                            }
                            if (bm.EmissionEnabled)
                            {
                                // Godot adds the texture to the colour or multiplies them (the glTF rule).
                                bool add = bm.EmissionTexture != null && bm.EmissionOperator == BaseMaterial3D.EmissionOperatorEnum.Add;
                                sm.SetShaderParameter("glow", add ? Colors.White : bm.Emission);
                                sm.SetShaderParameter("glow_energy", bm.EmissionEnergyMultiplier);
                                if (bm.EmissionTexture != null) sm.SetShaderParameter("glow_tex", bm.EmissionTexture);
                            }
                            FpCopies[src] = fp = sm;
                        }
                    }
                    mi.SetSurfaceOverrideMaterial(i, fp);
                }
            }
        }

        /// <summary>
        /// The near cut (GDD "First-person body, in the world"): what the
        /// local body draws with. The first-person shading WITHOUT the depth
        /// squeeze -- real depth, so a crate hides your shins, and it
        /// receives the sun's shadows -- plus a per-pixel discard of anything
        /// within NearCut of the eye, dithered over NearCutBand by a screen
        /// hash so a collar or a pauldron dissolves instead of slicing at the
        /// near plane. Wearers cast no shadow (the discard would punch holes
        /// in it); the shadows-only parts and the 3PM pieces cast the figure.
        /// </summary>
        public const float NearCut = 0.30f, NearCutBand = 0.05f;

        private const string NearCutCode = @"
uniform float NearCut = 0.30;
uniform float NearCutBand = 0.05;
float near_hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
void near_cut(vec3 v, vec2 frag) {
    float d = length(v);
    float t = clamp((d - NearCut) / NearCutBand, 0.0, 1.0);
    if (t < near_hash(frag)) discard;
}
";

        /// <summary>
        /// The torso's cap is a stand-in for the chest above it -- and that
        /// chest is a shadows-only caster sitting right on top of it, so
        /// from any sun the cap was black. On up-facing torso fragments
        /// (model-space normal, the cap) the shadow term is floored at
        /// CapShadowFloor; everything else, and a world shadow's darkening
        /// down to the floor, is plain Lambert.
        /// </summary>
        public const float CapShadowFloor = 0.65f;

        private const string CapLightCode = @"
uniform float CapShadowFloor = 0.65;
varying float v_cap;
void vertex() { v_cap = smoothstep(0.6, 0.9, NORMAL.y); }
void light() {
    float a = mix(ATTENUATION, max(ATTENUATION, CapShadowFloor), v_cap);
    DIFFUSE_LIGHT += clamp(dot(NORMAL, LIGHT), 0.0, 1.0) * a * LIGHT_COLOR / PI;
}
";

        private const string PbrFragment = @"
uniform vec4 albedo : source_color = vec4(1.0);
uniform float roughness = 0.6;
uniform float metallic = 0.0;
uniform sampler2D albedo_tex : source_color, hint_default_white, filter_linear_mipmap, repeat_enable;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform float normal_scale = 0.0;
uniform float alpha_cut = -1.0;
void fragment() {
    near_cut(VERTEX, FRAGCOORD.xy);
    vec4 tex = texture(albedo_tex, UV);
    if (albedo.a * tex.a < alpha_cut) discard;
    ALBEDO = albedo.rgb * tex.rgb;
    NORMAL_MAP = texture(normal_tex, UV).rgb;
    NORMAL_MAP_DEPTH = normal_scale;
    ROUGHNESS = roughness;
    METALLIC = metallic;
}";

        private const string VcFragment = @"
void fragment() {
    near_cut(VERTEX, FRAGCOORD.xy);
    ALBEDO = COLOR.rgb;
    ROUGHNESS = 1.0;
    METALLIC = 0.0;
}";

        /// <summary>Variant index: bit 0 pbr, bit 1 cull disabled, bit 2 the cap light.</summary>
        private static Shader NearCutShader(int v)
        {
            string code = "shader_type spatial;\nrender_mode " + ((v & 2) == 0 ? "cull_back" : "cull_disabled") +
                   ((v & 1) == 0 ? ", specular_disabled" : "") + ";\n" + NearCutCode +
                   ((v & 4) != 0 ? CapLightCode : "") + ((v & 1) != 0 ? PbrFragment : VcFragment);
            return (v & 1) != 0 ? new Shader { Code = code } : Look.Shader(code);   // textures need no Look
        }

        private static readonly Shader[] NearCutShaders =
        {
            NearCutShader(0), NearCutShader(1), NearCutShader(2), NearCutShader(3),
            NearCutShader(4), NearCutShader(5), NearCutShader(6), NearCutShader(7),
        };

        /// <summary>
        /// -selftest: every near-cut variant parses (a shader that fails to
        /// compile lists no uniforms) and carries NearCut/NearCutBand.
        /// </summary>
        public static bool NearCutShadersParse() => Array.TrueForAll(NearCutShaders, sh =>
        {
            var names = new HashSet<string>();
            foreach (Godot.Collections.Dictionary u in sh.GetShaderUniformList()) names.Add((string)u["name"]);
            return names.Contains("NearCut") && names.Contains("NearCutBand");
        });

        private static readonly Dictionary<(Material, bool), Material> NearCopies = new Dictionary<(Material, bool), Material>();
        private static readonly Material NoSource = new StandardMaterial3D { VertexColorUseAsAlbedo = true, VertexColorIsSrgb = true };

        /// <summary>
        /// The near-cut twin of `source`, cached per (source, cap): the
        /// vertex-colour variant for the shared shading, a pbr copy (albedo
        /// and its texture, normal map, roughness, metallic) for real
        /// materials, culling as the source does. `cap` adds the cap light
        /// (the torso). Null for anything that is not a BaseMaterial3D.
        /// </summary>
        public static Material NearCutFor(Material source, bool cap = false)
        {
            source ??= NoSource;
            if (NearCopies.TryGetValue((source, cap), out Material m)) return m;
            if (source is not BaseMaterial3D bm) return null;
            bool pbr = !bm.VertexColorUseAsAlbedo;
            int v = (pbr ? 1 : 0) | (bm.CullMode == BaseMaterial3D.CullModeEnum.Back ? 0 : 2) | (cap ? 4 : 0);
            var sm = new ShaderMaterial { Shader = NearCutShaders[v] };
            if (pbr)
            {
                sm.SetShaderParameter("albedo", bm.AlbedoColor);
                sm.SetShaderParameter("roughness", bm.Roughness);
                sm.SetShaderParameter("metallic", bm.Metallic);
                if (bm.AlbedoTexture != null) sm.SetShaderParameter("albedo_tex", bm.AlbedoTexture);
                if (bm.NormalEnabled && bm.NormalTexture != null)
                {
                    sm.SetShaderParameter("normal_tex", bm.NormalTexture);
                    sm.SetShaderParameter("normal_scale", bm.NormalScale);
                }
                // A blended surface (an armor decal) becomes a cut-out: the
                // near cut is an opaque pass, and a blended quad drawn
                // opaque was a cream slab over the plate.
                if (bm.Transparency == BaseMaterial3D.TransparencyEnum.AlphaScissor)
                    sm.SetShaderParameter("alpha_cut", bm.AlphaScissorThreshold);
                else if (bm.Transparency != BaseMaterial3D.TransparencyEnum.Disabled)
                    sm.SetShaderParameter("alpha_cut", 0.5f);
            }
            NearCopies[(source, cap)] = sm;
            return sm;
        }

        /// <summary>
        /// Every surface under `root` draws near-cut and casts no shadow
        /// (the local body's drawn parts and the pieces worn on them). Each
        /// mesh gets a shadows-only twin on the same skeleton with its own
        /// material: that twin is the 3PM's share of the whole-figure ground
        /// shadow, never punched by the discard. `cap`: the torso.
        /// </summary>
        public static void NearCutOverride(Node root, bool cap = false)
        {
            foreach (MeshInstance3D mi in new List<MeshInstance3D>(AssetRegistry.Descendants<MeshInstance3D>(root)))
            {
                if (mi.HasMeta("sa_shadow_twin")) continue;
                if (mi.GetParent() is Node parent)
                {
                    var twin = (MeshInstance3D)mi.Duplicate();
                    twin.Name = mi.Name + "_shadow";
                    twin.SetMeta("sa_shadow_twin", true);
                    twin.CastShadow = GeometryInstance3D.ShadowCastingSetting.ShadowsOnly;
                    parent.AddChild(twin);
                }
                mi.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
                if (mi.Mesh == null) continue;
                for (int i = 0; i < mi.Mesh.GetSurfaceCount(); i++)
                {
                    Material nc = NearCutFor(mi.GetActiveMaterial(i), cap);
                    if (nc != null) mi.SetSurfaceOverrideMaterial(i, nc);
                }
            }
        }

        private readonly Camera3D _eye;
        private readonly Node3D _fp;           // first-person arms holder, under the camera
        private readonly Node3D _muzzle;       // proxy, copied from the held weapon's muzzle
        private readonly Node3D _body;         // the real body, in the world
        private readonly uint _layers;
        private readonly AssetRegistry _assets;

        private Node3D _fpModel, _fpHeld, _fpMuzzle, _fpGrip;
        private FirstPersonAnim _fpAnim;
        private HandIk _fpIk;                  // the arms onto the gun, the blade or the fists' targets (Phase 27)
        private Vector3 _sightL, _frontL, _gripL, _boreL; // the held gun's sight, front post, grip and muzzle in its own frame
        private enum HoldKind { None, Gun, Blade, Fists }
        private HoldKind _kind = HoldKind.None;  // what Tick poses (None: still loading)
        private Basis _bladeL;                 // a blade's frame in its own: +Z grip -> tip, +Y its edge
        private Vector3 _knuckleB = Vector3.Up; // the right hand's knuckle line in that frame (HandIk.KnuckleOf): blades are rolled by it
        private Vector3? _knuckleL;            // a two-hander's left knuckle line in the weapon's frame (it turns round the haft by it)
        private Transform3D _foreFrameL;       // the gun's `fore` socket in its own frame
        private Node3D _slide, _cell, _spentCell;
        internal float ReloadProgress => ReloadU();
        private double _shotAt = -1;
        private ReloadPath _reloadPath;        // the left hand's reload path, built for the held gun
        private Node3D _fists;                 // empty hands: an invisible "weapon" whose grip/fore are the fists' targets
        private Node3D _bodyModel, _held;
        private CharacterAnim _bodyAnim;
        private string _heldAsset = "", _fpHeldAsset = "\u0000";   // "\u0000": nothing set up yet (not even the fists)

        private readonly Dictionary<string, string> _worn = new Dictionary<string, string>();
        private readonly Dictionary<string, string> _wornDrawn = new Dictionary<string, string>();
        private readonly Dictionary<string, Node3D> _wornNodes = new Dictionary<string, Node3D>();
        private readonly Dictionary<string, string> _fpWornDrawn = new Dictionary<string, string>();
        private readonly Dictionary<string, Node3D> _fpWornNodes = new Dictionary<string, Node3D>();

        private Vector2 _sway;
        internal bool ReducedMotion;
        private float _bobPhase, _kick, _moving;
        private bool _lowered, _aiming;
        private float _adsW;   // 0 hip .. 1 aimed: how far the gun is on the sight line
        private float _lowW;   // 0 hip .. 1 lowered
        private float _sprW;   // 0 hip .. 1 sprint pose (Phase 28)
        private float _reachHip, _reachAim;   // the gun pulled in (m, toward the eye) at hip / aimed until both arms reach it
        private static readonly float ReachRelax = T("ReachRelax", 0.25f);   // m/s: the fastest the hip pull lets go (arms pass 4)
        private const float ReachSlack = 0.035f;   // ...with this much bend left in the straighter arm (2 cm left char.ubc's support hand 1.2-1.7 cm short mid-ease)
        private static readonly Vector3 HipReachDir = new Vector3(-0.3f, -0.1f, 1f).Normalized();   // a gun's hip pull, camera space (+z toward the eye): in, a little left and down
        private double _reloadFrom, _reloadLen;   // the reload curve: started at, lasts (0: none)
        private double _swingFrom, _swingLen;     // the swing curve: started at, lasts (0: none)
        private SwingTable _swing;
        private (Vector3 p, Basis r) _swingStart, _bladeLast;   // the blade (grip, frame) when the swing began / last frame, before sway and bob
        private float _freezeU = -1f;             // the sheet: reload / swing held at this fraction (-1: run on the clock)
        private bool _sheetSprint;                // the sheet: the sprint pose without sprinting

        public ViewModel(Camera3D eye, Material material, uint layers, Node worldParent, AssetRegistry assets)
        {
            _eye = eye;
            _layers = layers;
            _assets = assets;

            // ---- first-person arms, under the camera ----
            _fp = new Node3D { Name = "FpArms" };
            eye.AddChild(_fp);
            PoseFp(Vector2.Zero, Vector3.Zero, 0f);
            _muzzle = new Node3D { Name = "muzzle", Position = new Vector3(0.1f, -0.15f, -0.6f) };
            eye.AddChild(_muzzle);

            AttachFp("char.player");

            // ---- body: a real object in the world, seen when you look down ----
            _body = new Node3D { Name = "LocalBody" };
            worldParent.AddChild(_body);
            BoxMesh.Attach(_body, "model", Models.PlayerLocal(), material, 0);
            // The head casts but does not draw. Without it the shadow on the
            // ground in front of you is headless.
            MeshInstance3D head = BoxMesh.Attach(_body, "head-shadow", Models.PlayerHead(), material, 0);
            head.CastShadow = GeometryInstance3D.ShadowCastingSetting.ShadowsOnly;

            AttachBody("char.player");
        }

        /// <summary>The body id both instances wear ("char.player" until SetBody).</summary>
        public string BodyId { get; private set; } = "char.player";

        /// <summary>
        /// Phase 16: the chosen character's body (GDD "Characters" Bodies) on
        /// both the first-person arms and the local body. The old instances
        /// go, armor and the held weapon are re-hung on the new ones. An id
        /// with no .glb falls back to char.player.
        /// </summary>
        public void SetBody(string bodyId)
        {
            if (string.IsNullOrEmpty(bodyId)) bodyId = "char.player";
            if (!_assets.Has(bodyId))
            {
                GD.Print($"viewmodel: body {bodyId} not in the manifest, wearing char.player");
                bodyId = "char.player";
            }
            if (bodyId == BodyId) return;
            BodyId = bodyId;

            if (_fpModel != null) { _fpModel.QueueFree(); _fpModel = null; }
            _fpAnim = null; _fpIk = null; _fists = null; _kind = HoldKind.None;
            // A gun hangs under the arms holder, not the model: it goes by hand.
            if (_fpHeld != null && GodotObject.IsInstanceValid(_fpHeld)) _fpHeld.QueueFree();
            _fpHeld = null; _fpMuzzle = null; _fpGrip = null; _fpHeldAsset = "\u0000";
            _fpWornDrawn.Clear(); _fpWornNodes.Clear();

            if (_bodyModel != null) { _bodyModel.QueueFree(); _bodyModel = null; }
            _bodyAnim = null;
            _held = null;
            _wornDrawn.Clear(); _wornNodes.Clear();

            AttachFp(bodyId);
            AttachBody(bodyId);
        }

        private void AttachFp(string bodyId)
        {
            _assets.Attach(bodyId, _fp, model =>
            {
                _fpModel = model;
                foreach (MeshInstance3D mi in AssetRegistry.Descendants<MeshInstance3D>(model))
                    if (mi.Name == "chest" || mi.Name == "torso" || mi.Name == "legs" || mi.Name == "head") mi.Visible = false;
                AssetRegistry.SetLayers(model, _layers);
                FpOverride(model);
                foreach (GeometryInstance3D g in AssetRegistry.Descendants<GeometryInstance3D>(model))
                    g.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
                _fpAnim = FirstPersonAnim.For(model);
                if (_fpAnim != null) _fpAnim.Class = _cls;
                foreach (Skeleton3D sk in AssetRegistry.Descendants<Skeleton3D>(model))
                {
                    _fpIk = new HandIk { Name = "HandIk", Active = false, InView = InView };
                    sk.AddChild(_fpIk);
                    break;
                }
                // Empty hands: the fists' targets ride an invisible node with
                // the model's own turn (so each hand keeps fp_unarmed's turn).
                _fists = new Node3D { Name = "FistTargets" };
                model.AddChild(_fists);
                _fists.AddChild(new Node3D { Name = "grip" });
                _fists.AddChild(new Node3D { Name = "fore" });
                DressFp();
                HoldFp(_heldAsset);
            });
        }

        private void AttachBody(string bodyId)
        {
            _assets.Attach(bodyId, _body, model =>
            {
                _bodyModel = model;
                // The 1PM (GDD "First-person body, in the world"): the
                // capped torso and the legs draw near-cut, in the world,
                // casting nothing; head, arms and the chest above the cap
                // are shadows-only, so the ground shadow is the whole figure.
                foreach (string part in new[] { "head", "arms", "chest" })
                {
                    Node3D n = AssetRegistry.FindNode(model, part);
                    if (n != null)
                        foreach (GeometryInstance3D g in AssetRegistry.Descendants<GeometryInstance3D>(n))
                            g.CastShadow = GeometryInstance3D.ShadowCastingSetting.ShadowsOnly;
                }
                if (AssetRegistry.FindNode(model, "torso") is Node3D torso) NearCutOverride(torso, cap: true);
                if (AssetRegistry.FindNode(model, "legs") is Node3D legs) NearCutOverride(legs);
                _bodyAnim = CharacterAnim.For(model);
                if (_bodyAnim != null) _bodyAnim.Class = _cls;
                EntityViews.Dress(_assets, a => a, _bodyModel, _worn, _wornDrawn, _wornNodes, local: true);
                string want = _heldAsset; _heldAsset = "\u0000"; Hold(want, _cls);
                foreach (Node3D n in AssetRegistry.Descendants<Node3D>(_body))
                    if (n.Name == "model" || n.Name == "head-shadow") n.Visible = false;
            });
        }

        /// <summary>The local body's model is attached (Wear lands on it now).</summary>
        public bool BodyReady => _bodyModel != null;

        /// <summary>Armor on our own body, and the arm pieces of it on the first-person arms. Takes the ASSET id.</summary>
        public void Wear(string slot, string asset)
        {
            _worn[slot] = asset ?? "";
            EntityViews.Dress(_assets, a => a, _bodyModel, _worn, _wornDrawn, _wornNodes, local: true);
            DressFp();
        }

        private void DressFp()
        {
            EntityViews.Dress(_assets, a => a, _fpModel, _worn, _fpWornDrawn, _fpWornNodes,
                keep: a => EntityViews.CoversArms(_assets, a), layers: _layers, material: FpMaterial);
            // The first-person arms wear only what is ON the forearms and
            // hands. Armor parts are separate meshes named "<bone>__<part>"
            // (art/tools/bpy/armor.py); a suit's chest plate and pauldrons sit
            // right under the camera and, drawn always-in-front, covered the
            // bottom of the view.
            foreach (Node3D piece in _fpWornNodes.Values)
                foreach (MeshInstance3D mi in AssetRegistry.Descendants<MeshInstance3D>(piece))
                {
                    string n = mi.Name.ToString();
                    mi.Visible = n.StartsWith("lowerarm") || n.StartsWith("hand") || n == "arms__under";
                    mi.ExtraCullMargin = FpCullMargin;   // as FpOverride: never culled
                }
            // A worn piece has its own skeleton (BoneMirror copies the clip's
            // pose into it): it repeats the arms' IK, or a vambrace would stay
            // where the clip put the forearm while the arm is on the gun.
            foreach (Node3D piece in _fpWornNodes.Values)
                foreach (Skeleton3D sk in AssetRegistry.Descendants<Skeleton3D>(piece))
                {
                    if (_fpIk != null && sk.GetNodeOrNull("HandIk") == null) sk.AddChild(new HandIk { Name = "HandIk", Source = _fpIk });
                    break;
                }
        }

        /// <summary>The barrel tip, in world space. Shots are DRAWN from here.</summary>
        public Vector3 MuzzlePosition => _muzzle.GlobalPosition;
        public Node3D Muzzle => _muzzle;
        public uint Layers => _layers;

        // ---- Phase 32 hooks (Game/WeaponMods.cs fits the attachments) ------

        /// <summary>The first-person gun's holder (null: none), and the body's shadow gun.</summary>
        public Node3D FpGun => _fpHeld != null && GodotObject.IsInstanceValid(_fpHeld) && _kind == HoldKind.Gun ? _fpHeld : null;
        public Node3D BodyGun => _held != null && GodotObject.IsInstanceValid(_held) ? _held : null;
        /// <summary>The held gun's iron rear sight in its own frame.</summary>
        public Vector3 IronSightL => _sightL;
        /// <summary>&gt; 0: the aimed FOV instead of AdsFov (a scope's zoom).</summary>
        public float AdsFovOverride;
        /// <summary>The ADS transition's length over the base 0.18 s (folded ads_time / 0.25).</summary>
        public float AdsTimeScale = 1f;
        /// <summary>A muzzle device's tip: the flash and the tracer start there instead of the gun's muzzle.</summary>
        public Node3D MuzzleOverride;
        private Vector3? _adsSightL;
        /// <summary>
        /// Aim along an optic's sight line (its `sight` → `front`, in the gun's
        /// own frame) instead of the iron sights; null restores them. The gun
        /// keeps its shouldered depth: the point aimed through is the optic
        /// line's point level with the iron rear sight along the bore.
        /// </summary>
        public void SetAdsSight(Vector3? sightL, Vector3? frontL)
        {
            if (sightL is not Vector3 s || frontL is not Vector3 f || (f - s).LengthSquared() < 1e-10f) { _adsSightL = null; return; }
            Vector3 dir = (f - s).Normalized();
            _adsSightL = s + dir * (_sightL - s).Dot(dir);
        }

        /// <summary>Something in hand: the fire gate.</summary>
        public bool Armed => _heldAsset != "" && _heldAsset != "\u0000";
        /// <summary>Phase 28: aimed down the sights as of the last Tick (armed, not lowered).</summary>
        public bool Aiming => _aiming;
        /// <summary>A wall ahead has the gun lowered (as of the last Tick).</summary>
        public bool Lowered => _lowered;
        /// <summary>0 hip .. 1 aimed, eased as the gun moves (the crosshair fades on it).</summary>
        public float AdsWeight => Ease(_adsW);
        /// <summary>Phase 28: the body is sprinting (Boot sets it each frame); a gun goes to its sprint pose.</summary>
        public bool Sprinting { get; set; }
        /// <summary>The gun is up enough to shoot: not (still) in its sprint or lowered pose.</summary>
        public bool GunUp => _sprW <= 0.35f && _lowW <= 0.5f && !Swapping;
        private string _cls = "";

        // Another weapon (docs/MOVES.md "Weapon swap"): the old one sinks out of
        // the view, the new one comes up from there.
        internal const float SwapDown = 0.2f, SwapUp = 0.3f, SwapDrop = 0.42f;
        private string _nextAsset, _nextCls = "";   // what comes up once the old one is down; null: nothing waits
        private float _swapW;                       // 0 in place .. 1 out of the view
        /// <summary>Neither the old weapon nor the new one is ready.</summary>
        public bool Swapping => _nextAsset != null || _swapW > 0f;

        /// <summary>The same, in the time it takes: call it every frame with what the hands should hold.</summary>
        public void SwapTo(string asset, string cls)
        {
            asset ??= "";
            if (asset == _heldAsset) { _nextAsset = null; return; }
            if (Armed) { (_nextAsset, _nextCls) = (asset, cls); return; }
            Hold(asset, cls);
            _swapW = 1f;
        }

        private void AdvanceSwap(float dt)
        {
            _swapW = Mathf.MoveToward(_swapW, _nextAsset != null ? 1f : 0f, dt / (_nextAsset != null ? SwapDown : SwapUp));
            if (_nextAsset != null && _swapW >= 1f) Hold(_nextAsset, _nextCls);
        }

        /// <summary>
        /// The equipped weapon, by ASSET id ("" for empty hands): in the
        /// first-person hand, drawn, and in the body's hand, shadows-only,
        /// with both instances on their armed clips.
        /// </summary>
        public void Hold(string asset, string cls = "")
        {
            asset ??= "";
            _nextAsset = null;
            if (asset == _heldAsset) return;
            _heldAsset = asset;
            _cls = cls;
            if (_bodyAnim != null) _bodyAnim.Class = cls;
            if (_fpAnim != null) _fpAnim.Class = cls;
            HoldFp(asset);
            if (_bodyModel == null) return;
            if (_held != null) { _held.QueueFree(); _held = null; }
            if (_bodyAnim != null) _bodyAnim.Armed = asset != "";
            if (asset == "") return;
            Node3D hand = AssetRegistry.FindNode(_bodyModel, "hand.r");
            if (hand == null) return;
            _assets.Attach(asset, hand, weapon =>
            {
                _held = weapon;
                foreach (GeometryInstance3D g in AssetRegistry.Descendants<GeometryInstance3D>(weapon))
                    g.CastShadow = GeometryInstance3D.ShadowCastingSetting.ShadowsOnly;
                float sc = hand.GlobalBasis.Scale.X;
                if (sc > 1e-4f) weapon.Scale = Vector3.One / sc;
                weapon.AddChild(new AlignToForearm { Weapon = weapon, Hand = hand, Model = _bodyModel, Blade = cls.StartsWith("_melee"), HoldClass = AlignToForearm.HoldOf(cls) });   // HoldClass as Entities passes it (framing pass: it was dropped here, so the shadow guessed its hold)
            });
        }

        private void HoldFp(string asset)
        {
            if (_fpModel == null || asset == _fpHeldAsset) return;
            ResetGather();
            _fpHeldAsset = asset;
            if (_fpHeld != null) { _fpHeld.QueueFree(); _fpHeld = null; _fpMuzzle = null; _fpGrip = null; }
            if (_fpIk != null) { _fpIk.Active = false; _fpIk.Weapon = null; _fpIk.Grab[0] = _fpIk.Grab[1] = null; _fpIk.Pole[0] = _fpIk.Pole[1] = null; }
            if (_fpAnim != null) { _fpAnim.Armed = asset != ""; _fpAnim.Class = _cls; }
            _kind = HoldKind.None;
            _reloadLen = 0; _swingLen = 0; _swing = null; _bladeSpinSet = false;
            AnimationPlayer ap = null;
            foreach (AnimationPlayer p in AssetRegistry.Descendants<AnimationPlayer>(_fpModel)) { ap = p; break; }
            if (asset == "")
            {
                HoldFists(ap);
                _kind = _fpIk?.Active == true ? HoldKind.Fists : HoldKind.None;
                GD.Print($"viewmodel: empty hands on {BodyId}, fists {(_kind == HoldKind.Fists ? "on ik" : "OFF")}");
                return;
            }
            // Weapon-first (Phase 27): a gun or a blade hangs under the arms
            // holder, placed by Tick in camera space, and HandIk puts the hands
            // on it (task 4: blades too, by the `hold.melee*` empties).
            bool blade = _cls.StartsWith("_melee");
            _assets.Attach(asset, _fp, weapon =>
            {
                _fpHeld = weapon;
                _slide = AssetRegistry.FindNode(weapon,"pulserSlide");
                var pistolCell = AssetRegistry.FindNode(weapon,"pulserCell");
                _cell = pistolCell ?? AssetRegistry.FindNode(weapon,"magazine");
                _spentCell = null;
                if (_cell != null)
                {
                    _spentCell = (Node3D)_cell.Duplicate();
                    _spentCell.Name = "SpentMagazine";
                    _spentCell.Visible = false;
                    _cell.GetParent().AddChild(_spentCell);
                    // Only the incoming magazine has a bright charge strip at the feed end.
                    // It disappears inside the grip when seated.
                    if (pistolCell != null)
                    {
                        var charge = WorkEffect.Box(_cell,new(.022f,.006f,.027f),new Color("52ebdd"),true);
                        charge.Position = new(0,.048f,.016f);
                        charge.RotationDegrees = new(-16,0,0);
                        charge.Layers = _layers;
                    }
                }
                _shotAt = -1;
                AssetRegistry.SetLayers(weapon, _layers);
                FpOverride(weapon);
                foreach (GeometryInstance3D g in AssetRegistry.Descendants<GeometryInstance3D>(weapon))
                    g.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
                _fpMuzzle = AssetRegistry.FindNode(weapon, "muzzle");
                _fpGrip = AssetRegistry.FindNode(weapon, "grip");
                // The weapon's own frame (bore / blade +Z, top / edge +Y after the holder's flip).
                Transform3D inv = weapon.GlobalTransform.AffineInverse();
                Vector3 L(Node3D n) => inv * n.GlobalPosition;
                _gripL = _fpGrip != null ? L(_fpGrip) : Vector3.Zero;
                Animation clip = ap != null ? ap.GetAnimation(CharacterAnim.Clip(ap, "fp_idle", _cls)) : null;
                string hold;
                if (blade)
                {
                    Vector3 tip = _fpMuzzle != null ? L(_fpMuzzle) : _gripL + Vector3.Back;
                    _bladeL = Aligned(tip - _gripL, Vector3.Up);
                    Node3D bfore = AssetRegistry.FindNode(weapon, "fore");
                    _foreFrameL = bfore != null ? new Transform3D((inv.Basis * bfore.GlobalBasis).Orthonormalized(), L(bfore)) : new Transform3D(Basis.Identity, _gripL);
                    hold = _cls == "_melee2h" ? "melee2h" : "melee";
                }
                else
                {
                    Node3D sight = AssetRegistry.FindNode(weapon, "sight"), front = AssetRegistry.FindNode(weapon, "front");
                    _sightL = sight != null ? L(sight) : _gripL + Vector3.Up * SightAboveGrip;
                    _frontL = front != null ? L(front) : _fpMuzzle != null ? L(_fpMuzzle) + (_sightL.Y - L(_fpMuzzle).Y) * Vector3.Up : _sightL + Vector3.Back;
                    _boreL = _fpMuzzle != null ? L(_fpMuzzle) : _sightL;
                    Node3D fore = AssetRegistry.FindNode(weapon, "fore");
                    _foreFrameL = fore != null ? new Transform3D((inv.Basis * fore.GlobalBasis).Orthonormalized(), L(fore)) : new Transform3D(Basis.Identity, _gripL);
                    // Long guns share the rifle's grip and fore-end (human.py FP_GUN).
                    hold = _cls == "_pistol" ? "pistol" : "rifle";
                    _reloadPath = ReloadPath.For(_cls == "_pistol", _gripL, _foreFrameL, _frontL - _sightL, AssetRegistry.FindNode(weapon, "mag") is Node3D mag ? L(mag) : (Vector3?)null);
                }
                if (_fpIk != null)
                {
                    _fpIk.Active = _fpIk.Reference(_fpModel, clip, weapon, hold);
                    _fpIk.WeightR = _fpIk.WeightL = 1f;
                    _fpIk.Straight = blade ? BladeElbowStraight : _cls == "_pistol" ? PistolElbowStraight : GunElbowStraight;
                    _fpIk.KeepUnder = !blade;
                }
                if (blade)
                {
                    _knuckleB = _fpIk?.Active == true && _fpIk.KnuckleOf(0) is Vector3 kw ? (_bladeL.Inverse() * kw).Normalized() : Vector3.Up;
                    _knuckleL = _fpIk?.Active == true ? _fpIk.KnuckleOf(1) : null;
                }
                _kind = blade ? HoldKind.Blade : HoldKind.Gun;
                GD.Print($"viewmodel: {asset} weapon-first on {BodyId}, hand ik {(_fpIk?.Active == true ? (_fpIk.Held ? "on, hold empties" : "on, palm mounts") : "OFF")}"
                    + (blade ? "" : $", reload hand to the {(_reloadPath.FromNode ? "mag node" : "magazine derived from grip")}"));
                if (blade) PoseBlade(Vector2.Zero, Vector3.Zero); else PoseWeapon();
            });
        }

        /// <summary>
        /// Empty hands (task 4): each palm mount on its fist target, the
        /// hand keeping fp_unarmed's turn and fingers (no hold empties).
        /// </summary>
        private void HoldFists(AnimationPlayer ap)
        {
            if (_fpIk == null || _fists == null) return;
            PoseFists(Vector2.Zero, Vector3.Zero);
            _fpIk.Straight = 0f;
            _fpIk.KeepUnder = true;
            _fpIk.Active = _fpIk.Reference(_fpModel, ap != null && ap.HasAnimation("fp_unarmed") ? ap.GetAnimation("fp_unarmed") : null, _fists);
            _fpIk.WeightR = _fpIk.WeightL = 1f;
        }

        private AnimationPlayer FpPlayer()
        {
            if (_fpModel != null)
                foreach (AnimationPlayer p in AssetRegistry.Descendants<AnimationPlayer>(_fpModel)) return p;
            return null;
        }

        /// <summary>
        /// The trigger went down: kick the gun (PoseWeapon). `scale` is the
        /// weapon's recoil_v over the pulse rifle's, eased by a square root
        /// (so a DMR thumps and an SMG chatters, neither wildly).
        /// </summary>
        /// <summary>
        /// Phase 30 weapon wear: the server grows spread up to x1.5 as the
        /// equipped weapon's durability falls under 25 % (linear to x1.5 at 0);
        /// the view's recoil kick scales the same way. 1 when unknown.
        /// </summary>
        public static float WearScale(int dur, int durMax)
        {
            if (durMax <= 0) return 1f;
            float f = Mathf.Clamp((float)dur / durMax, 0f, 1f);
            return f >= 0.25f ? 1f : 1f + 0.5f * (0.25f - f) / 0.25f;
        }

        public void Fire(float scale = 1f)
        {
            _shotAt = Clock.Now;
            _kick = KickMetres * Mathf.Clamp(Mathf.Sqrt(Mathf.Max(scale, 0f)), 0.6f, 1.8f);
        }

        /// <summary>
        /// A melee swing: `clip` (attack / attack_spin) as a curve of the
        /// blade in camera space (task 4) lasting `seconds` (the weapon's
        /// interval, so a held button chains swings back to back), and the
        /// body's clip for the shadow and other players.
        /// </summary>
        public void Swing(string clip, double seconds = 0.6)
        {
            _bodyAnim?.Attack(Clock.Now, clip);
            if (_kind != HoldKind.Blade) return;
            Swings++;
            SwingStarted?.Invoke();
            _swing = SwingTable.For(_cls, clip).Bake(_knuckleB);
            _swingStart = Mathf.Abs(_bladeLast.r.Determinant()) > 0.5f ? _bladeLast : BladeBase();
            _swingFrom = Clock.Now;
            _swingLen = seconds > 0.05 ? seconds : 0.6;
        }

        /// <summary>Swings started on a blade (the rig counts them).</summary>
        public int Swings { get; private set; }
        public System.Action SwingStarted;

        /// <summary>R was pressed with a gun in hand: the reload curves (gun and left hand), stretched to the weapon's time.</summary>
        public void Reload(double seconds)
        {
            if (seconds > 0 && _kind == HoldKind.Gun) { _reloadFrom = Clock.Now; _reloadLen = seconds; }
        }

        /// <summary>The reload's progress 0..1 (-1: none): on the clock, or the sheet's frozen fraction.</summary>
        private float ReloadU()
        {
            if (_reloadLen <= 0) return -1f;
            if (_freezeU >= 0f) return _freezeU;
            double u = (Clock.Now - _reloadFrom) / _reloadLen;
            if (u >= 1) { _reloadLen = 0; return -1f; }
            return (float)Math.Max(u, 0);
        }

        private float SwingU()
        {
            if (_swingLen <= 0 || _swing == null) return -1f;
            if (_freezeU >= 0f) return _freezeU;
            double u = (Clock.Now - _swingFrom) / _swingLen;
            if (u >= 1) { _swingLen = 0; return -1f; }
            return (float)Math.Max(u, 0);
        }

        /// <summary>
        /// The rig's `-uiFpSheet`: every pose of what is in hand worth a look,
        /// each a name (the file name: the old clip names, so tools/fp_sheet.sh
        /// still lays them out) and a fraction. Since task 4 no first-person
        /// clip moves the arms: these are the code poses (hip, aimed, lowered,
        /// sprint) and the reload / swing curves frozen at those fractions.
        /// </summary>
        public IEnumerable<(string clip, float at)> FpSheet()
        {
            string c = _cls;
            switch (_kind)
            {
                case HoldKind.Fists:
                    yield return ("fp_unarmed", 0f);
                    break;
                case HoldKind.Gun:
                    foreach (string n in new[] { "fp_idle", "fp_ads", "fp_lower", "fp_sprint" }) yield return (n + c, 0f);
                    foreach (float u in SheetU) yield return ("fp_reload" + c, u);
                    break;
                case HoldKind.Blade:
                    foreach (string n in new[] { "fp_idle", "fp_lower", "fp_sprint" }) yield return (n + c, 0f);
                    foreach (float u in SheetU) yield return ("fp_attack" + c, u);
                    foreach (float u in SheetU) yield return ("fp_attack_spin" + c, u);
                    break;
            }
        }

        private static readonly float[] SheetU = OS.GetEnvironment("SA_VM_SheetU") is string su && su != ""
            ? Array.ConvertAll(su.Split(','), x => float.Parse(x, System.Globalization.CultureInfo.InvariantCulture))
            : new[] { 0f, 0.12f, 0.2f, 0.28f, 0.36f, 0.48f, 0.62f, 0.8f };

        /// <summary>Hold the sheet's pose `clip` (a name from FpSheet) at fraction `at`. The rig sets aim and lowering from the name.</summary>
        public void FpPose(string clip, float at)
        {
            _sheetSprint = clip.StartsWith("fp_sprint");
            _reloadLen = 0; _swingLen = 0; _freezeU = -1f;
            if (clip.StartsWith("fp_reload")) { Reload(2.0); _freezeU = at; }
            else if (clip.StartsWith("fp_attack")) { Swing(clip.StartsWith("fp_attack_spin") ? "attack_spin" : "attack"); _freezeU = at; }
        }

        public const string MotionHeader = "gapR,gapL,sx,sy,sz,bx,by,bz,hrx,hry,hrz,hlx,hly,hlz";
        /// <summary>Task 4: columns the rig appends AFTER its view columns (fp_motion reads by header name).</summary>
        public const string MotionTailHeader = "short,curve,wristR,wristL,flexR,devR,rollR,flexL,devL,rollL";

        /// <summary>
        /// One frame of the first-person hold, for the rig's `-uiMotion`:
        /// metres from each hand's mount to where HandIk sent it -- its socket
        /// on the weapon (`grip`, `fore`), or during a reload the left hand's
        /// point on the reload curve, or a fist's target (-1 for a hand with
        /// no target: a one-hander's free left hand) -- then in camera space
        /// (x right, y up, z ahead) the sight (a blade's grip; for fists the
        /// right fist's target), the bore (a blade: grip -> tip) and both mounts.
        /// </summary>
        public string MotionSample()
        {
            Transform3D inv = _eye.GlobalTransform.AffineInverse();
            Vector3 Cam(Vector3 w) { Vector3 c = inv * w; return new Vector3(c.X, c.Y, -c.Z); }
            // Each hand's node that HandIk puts on its target: the hold empty
            // when the body has them (its origin IS the socket's), else the palm mount.
            bool ik = _fpIk != null && _fpIk.Active;
            Node3D hr = ik && _fpIk.MountOf(0) is Node3D mr && IsInstanceValidNode(mr) ? mr : _fpModel != null ? AssetRegistry.FindNode(_fpModel, "hand.r") : null;
            Node3D hl = ik && _fpIk.MountOf(1) is Node3D ml && IsInstanceValidNode(ml) ? ml : _fpModel != null ? AssetRegistry.FindNode(_fpModel, "hand.l") : null;
            Vector3? tr = ik ? _fpIk.TargetOf(0) : null, tl = ik ? _fpIk.TargetOf(1) : null;
            bool held = _fpHeld != null && IsInstanceValidNode(_fpHeld);
            Node3D grip = held ? AssetRegistry.FindNode(_fpHeld, "grip") : null;
            Node3D sight = held ? AssetRegistry.FindNode(_fpHeld, "sight") ?? grip : null;
            Node3D muzzle = held ? AssetRegistry.FindNode(_fpHeld, "muzzle") : null;
            float gapR = hr != null && tr is Vector3 a ? hr.GlobalPosition.DistanceTo(a) : -1f;
            float gapL = hl != null && tl is Vector3 c ? hl.GlobalPosition.DistanceTo(c) : -1f;
            Vector3 s = sight != null ? Cam(sight.GlobalPosition) : tr is Vector3 t0 ? Cam(t0) : Vector3.Zero;
            Vector3 b = grip != null && muzzle != null
                ? (Cam(muzzle.GlobalPosition) - Cam(grip.GlobalPosition)).Normalized() : Vector3.Zero;
            Vector3 r = hr != null ? Cam(hr.GlobalPosition) : Vector3.Zero;
            Vector3 l = hl != null ? Cam(hl.GlobalPosition) : Vector3.Zero;
            return FormattableString.Invariant(
                $"{gapR:F4},{gapL:F4},{s.X:F4},{s.Y:F4},{s.Z:F4},{b.X:F4},{b.Y:F4},{b.Z:F4},{r.X:F4},{r.Y:F4},{r.Z:F4},{l.X:F4},{l.Y:F4},{l.Z:F4}");
        }

        /// <summary>The task-4 tail of a `-uiMotion` row: HandIk.Short (m, + = an arm short of its target), the running curve's fraction (-1: none) and (framing pass) each wrist's bend, deg (-1: unknown).</summary>
        public string MotionTail()
        {
            float u = _kind == HoldKind.Blade ? SwingU() : _kind == HoldKind.Gun ? ReloadU() : -1f;
            float sh = _fpIk != null && _fpIk.Active ? _fpIk.Short : 0f;
            float wr = _fpIk != null && _fpIk.Active ? _fpIk.WristBend(0) : -1f, wl = _fpIk != null && _fpIk.Active ? _fpIk.WristBend(1) : -1f;
            string A(int side) => _fpIk != null && _fpIk.Active && _fpIk.Anatomy(side) is var (f, d, r) ? FormattableString.Invariant($"{f:F1},{d:F1},{r:F1}") : "0,0,0";
            return FormattableString.Invariant($"{sh:F4},{u:F3},{wr:F1},{wl:F1},{A(0)},{A(1)}");
        }

        public string FpAudit()
        {
            // `lift` is the old framing trim, gone in task 4 (always 0; tools/fp_sheet.sh still reads it).
            var sb = new System.Text.StringBuilder($"{BodyId} held={_heldAsset} lift=(0.000,0.000,0.000)");
            sb.Append(FormattableString.Invariant($" reach=({_reachHip:F3},{_reachAim:F3})"));
            if (_kind == HoldKind.Gun && _fpHeld != null)
            {
                // Where the bore and the sight line cross the plane Converge metres out, off the crosshair (degrees right, up).
                string Off(Vector3 a, Vector3 dir)
                {
                    Transform3D g = _eye.GlobalTransform.AffineInverse() * _fpHeld.GlobalTransform;
                    Vector3 p = g * a, d = (g.Basis * dir).Normalized();
                    if (d.Z > -1e-3f) return "away";
                    Vector3 hit = p + d * ((-Converge - p.Z) / d.Z);
                    return FormattableString.Invariant($"{Mathf.RadToDeg(Mathf.Atan2(hit.X, Converge)):F1},{Mathf.RadToDeg(Mathf.Atan2(hit.Y, Converge)):F1}");
                }
                sb.Append($" bore=({Off(_boreL, _frontL - _sightL)}) sights=({Off(_adsSightL ?? _sightL, _frontL - _sightL)})");
            }
            if (_fpIk != null && _fpIk.Active) sb.Append($" wrist=({_fpIk.WristBend(0):F0},{_fpIk.WristBend(1):F0}) anat=({_fpIk.AnatomyText()})");
            if (_fpIk != null && _fpIk.Active)
            {
                // Arms pass 3 tuning: the shoulder that would give a neutral
                // power grip (R: 25 ext, 8 ulnar, roll -30; L: 10 ext, 0, roll +20; elbow 95 / 100).
                Transform3D ei = _eye.GlobalTransform.AffineInverse();
                string I(int s, float f, float d, float r, float b) => _fpIk.IdealShoulder(s, f, d, r, b) is Vector3 w && ei * w is Vector3 c ? FormattableString.Invariant($"{c.X:F2},{c.Y:F2},{-c.Z:F2}") : "-";
                sb.Append($" ideal=({I(0, T("IdR_f", -25f), T("IdR_d", -8f), T("IdR_r", -30f), T("IdR_b", 95f))}|{I(1, T("IdL_f", -10f), T("IdL_d", 0f), T("IdL_r", 20f), T("IdL_b", 100f))})");
                float Place(int side, Vector3 sw, Vector3 ew) => ShoulderPlace(side, sw, ew);
                for (int side = 0; side < 2; side++)
                    if (_fpIk.BestShoulder(side, (a, b) => Place(side, a, b), side == 0 && _kind == HoldKind.Gun ? T("BsFlexR", -20f) : 0f, side == 0 && _kind == HoldKind.Gun ? T("BsDevR", -8f) : 0f) is var (bw, bf, bd, br))
                    {
                        Vector3 c = ei * bw;
                        sb.Append(FormattableString.Invariant($" best{(side == 0 ? "R" : "L")}=({c.X:F2},{c.Y:F2},{-c.Z:F2} @{bf:F0}/{bd:F0}/{br:F0})"));
                    }
                if (OS.GetEnvironment("SA_VM_IdGrid") != "")
                    foreach (float b in new[] { 80f, 100f, 120f, 140f })
                        foreach (float r in new[] { -60f, -30f, 0f, 30f, 60f })
                            GD.Print(FormattableString.Invariant($"idgrid b={b} r={r} R={I(0, -25f, -8f, r, b)} L={I(1, -10f, 0f, r, b)}"));
            }
            if (_fpModel == null) return sb.ToString();
            float ty = Mathf.Tan(Mathf.DegToRad(_eye.Fov / 2f));
            Vector2 vp = _eye.GetViewport().GetVisibleRect().Size;
            float tx = ty * vp.X / Mathf.Max(1f, vp.Y);
            foreach (Skeleton3D sk in AssetRegistry.Descendants<Skeleton3D>(_fpModel))
            {
                foreach (string bone in new[] { "upperarm_r", "upperarm_l", "lowerarm_r", "lowerarm_l" })
                {
                    int i = sk.FindBone(bone);
                    if (i < 0) continue;
                    // On a gun the arms are HandIk's, not the clip's (Skeleton3D restores the clip after its modifiers).
                    Transform3D pose = _fpIk != null && _fpIk.Active && _fpIk.Solved.TryGetValue(i, out Transform3D solved) ? solved : sk.GetBoneGlobalPose(i);
                    Vector3 c = _eye.GlobalTransform.AffineInverse() * (sk.GlobalTransform * pose.Origin);
                    float z = -c.Z;
                    bool inFrame = z > _eye.Near && Mathf.Abs(c.X) < tx * z && Mathf.Abs(c.Y) < ty * z;
                    sb.Append($" {bone}=({c.X:F2},{c.Y:F2},{z:F2}){(inFrame ? "IN" : "")}");
                }
                break;
            }
            foreach (string mount in new[] { "hand.r", "hand.l" })
                if (AssetRegistry.FindNode(_fpModel, mount) is Node3D m)
                {
                    Vector3 c = _eye.GlobalTransform.AffineInverse() * m.GlobalPosition;
                    sb.Append($" {mount}=({c.X:F2},{c.Y:F2},{-c.Z:F2})");
                }
            sb.Append(FrameAudit());
            return sb.ToString();
        }

        /// <summary>
        /// The framing pass (2026-12-19): where the held thing falls on the
        /// screen, as fractions (x from the left, y from the top; 0.5 is the
        /// crosshair) -- the top, left and right of its projected bounds
        /// (mesh box corners in front of the near plane, clamped to the
        /// frame), its muzzle / tip, and both hand mounts. `near`: the
        /// nearest box corner's depth (m) -- under the camera's near plane
        /// is a clip.
        /// </summary>
        private string FrameAudit()
        {
            if (_eye.GetViewport() is not Viewport vp) return "";
            Vector2 size = vp.GetVisibleRect().Size;
            Transform3D inv = _eye.GlobalTransform.AffineInverse();
            Vector2? F(Vector3 w)
            {
                if (_eye.IsPositionBehind(w)) return null;
                Vector2 p = _eye.UnprojectPosition(w);
                return new Vector2(p.X / size.X, p.Y / size.Y);
            }
            string P(Vector2? f) => f is Vector2 v ? FormattableString.Invariant($"{v.X:F2},{v.Y:F2}") : "-";
            var sb = new System.Text.StringBuilder(" frame=(");
            if (_fpHeld != null && IsInstanceValidNode(_fpHeld))
            {
                // Every vertex (and each triangle's edge midpoints) of the
                // held meshes: the screen bounds of what is in front of the
                // near plane and in the frame, and `clip`: how far (cm) the
                // worst point inside the view's cone sits nearer than the
                // near plane (0: none -- nothing cut by the lens).
                float top = 2f, left = 2f, right = -1f, bottom = -1f, clip = 0f;
                float ty = Mathf.Tan(Mathf.DegToRad(_eye.Fov / 2f)), tx = ty * size.X / Mathf.Max(1f, size.Y);
                foreach (MeshInstance3D mi in AssetRegistry.Descendants<MeshInstance3D>(_fpHeld))
                {
                    if (!mi.Visible || mi.Mesh == null) continue;
                    Vector3[] faces = mi.Mesh.GetFaces();
                    var pts = new List<Vector3>(faces);
                    for (int i = 0; i + 2 < faces.Length; i += 3)
                        for (int j = 0; j < 3; j++) pts.Add((faces[i + j] + faces[i + (j + 1) % 3]) * 0.5f);
                    foreach (Vector3 lp in pts)
                    {
                        Vector3 w = mi.GlobalTransform * lp, c = inv * w;
                        float z = -c.Z;
                        if (z < _eye.Near)
                        {
                            if (Mathf.Abs(c.X) < tx * _eye.Near && Mathf.Abs(c.Y) < ty * _eye.Near) clip = Mathf.Max(clip, (_eye.Near - z) * 100f);
                            continue;
                        }
                        if (F(w) is not Vector2 f || f.X < 0f || f.X > 1f || f.Y < 0f || f.Y > 1f) continue;
                        top = Mathf.Min(top, f.Y); bottom = Mathf.Max(bottom, f.Y);
                        left = Mathf.Min(left, f.X); right = Mathf.Max(right, f.X);
                    }
                }
                sb.Append(FormattableString.Invariant($"top {top:F2} left {left:F2} right {right:F2} bottom {bottom:F2} clip {clip:F1}"));
                if (_fpMuzzle != null && IsInstanceValidNode(_fpMuzzle)) sb.Append(" muzzle " + P(F(_fpMuzzle.GlobalPosition)));
            }
            if (_fpModel != null)
                foreach (string mount in new[] { "hand.r", "hand.l" })
                    if (AssetRegistry.FindNode(_fpModel, mount) is Node3D m) sb.Append($" {mount} {P(F(m.GlobalPosition))}");
            return sb.Append(')').ToString();
        }

        /// <summary>The first-person arms and weapon (hidden while seated).</summary>
        public bool ArmsVisible
        {
            get => _fp.Visible;
            set => _fp.Visible = (value || DownedArms) && !RigThird;
        }

        /// <summary>
        /// Phase 31 downed (arms pass 4, set by Boot.Arms): the empty hands stay
        /// in view, low on the ground ahead of the low eye, pulling in turn
        /// while the body crawls (FistDownR/L) -- no weapon, nothing floating.
        /// </summary>
        public bool DownedArms;
        private static readonly Vector3 FistDownR = new Vector3(0.20f, -0.27f, -0.48f), FistDownL = new Vector3(-0.20f, -0.28f, -0.44f);   // low at the bottom edge (the eye is ~0.5 m off the ground; lower is out of the view)
        private const float DownStroke = 0.10f;   // m each hand reaches ahead / pulls back while crawling
        private float _downPhase, _downMove;       // the crawl's stroke phase (one cycle a 1.3 s, human.py CRAWL_CYCLE, at 0.8 m/s) and how much of it shows

        /// <summary>Rig only (-uiThird, Boot.Arms): the first-person arms and the local body stay hidden; a third-person stand-in is drawn instead.</summary>
        public bool RigThird;

        /// <summary>
        /// The local body, hidden while seated: the on-foot predictor is not
        /// stepped in a vehicle, so the body would stand where you boarded
        /// while the rover drives off. Same rule other clients apply to any
        /// seated row (GDD "Seats and occupancy").
        /// </summary>
        public bool BodyVisible
        {
            get => _body.Visible;
            set => _body.Visible = value && !RigThird;
        }

        /// <summary>
        /// The own body's Sim.Move: a roll or a climb lowers the gun, and the legs under
        /// the eye crouch and slide where the body has the clips.
        /// </summary>
        public byte Move;
        /// <summary>In water that carries the body: the hands are busy, and no body is drawn under the eye.</summary>
        public bool Swims;
        /// <summary>False while the drawn body would stand or tumble around a lowered eye: no clips for the move, a roll, or a climb.</summary>
        public bool BodyFollows => !Swims && (Move == Sim.Move.None || (!Sim.Move.HandsBusy(Move) && _bodyAnim?.HasMove(Move) == true));

        /// <summary>
        /// The arms holder's rest: the body's eye (0, 1.7, 0) on the camera
        /// and its forward down −Z. `Attach` already turned the glTF model to
        /// +Z (one ModelFlip); the camera looks down −Z, so the holder flips
        /// it back. Rotations pivot about the EYE, not the feet 1.7 m below.
        /// </summary>
        public static Transform3D FpHolder(Basis r, Vector3 offset) =>
            new Transform3D(r * Frame.ModelFlip, r * new Vector3(0f, -FpsController.EyeHeight, 0f) + offset);

        private static Basis SwayBasis(Vector2 swayDeg, float pitchDeg) => Basis.FromEuler(new Vector3(
            Mathf.DegToRad(-swayDeg.Y + pitchDeg), Mathf.DegToRad(-swayDeg.X), 0f));

        private void PoseFp(Vector2 swayDeg, Vector3 bob, float kick)
        {
            Basis r = SwayBasis(swayDeg, kick / KickMetres * KickPitchDeg);
            _fp.Transform = FpHolder(r, bob + new Vector3(0f, 0f, kick));
        }

        /// <summary>A world point inside the eye's view (a 3 % margin in from each edge), for HandIk's elbow choice.</summary>
        private bool InView(Vector3 w)
        {
            Vector3 c = _eye.GlobalTransform.AffineInverse() * w;
            float z = -c.Z;
            if (z <= _eye.Near) return false;
            float ty = Mathf.Tan(Mathf.DegToRad(_eye.Fov / 2f)) * 1.03f;
            Vector2 vp = _eye.GetViewport()?.GetVisibleRect().Size ?? new Vector2(16f, 9f);
            float tx = ty * vp.X / Mathf.Max(1f, vp.Y);
            return Mathf.Abs(c.X) < tx * z && Mathf.Abs(c.Y) < ty * z;
        }

        /// <summary>An orthonormal frame with +Z along `fwd` and +Y as near `up` as it can be.</summary>
        private static Basis Aligned(Vector3 fwd, Vector3 up)
        {
            Vector3 z = fwd.Normalized(), x = up.Cross(z).Normalized();
            return new Basis(x, z.Cross(x), z);
        }

        /// <summary>The gun in camera space (x right, y up, −z ahead) with its `local` point at `at` and its line of sight along `los`, top up.</summary>
        private Transform3D GunAt(Vector3 at, Vector3 local, Vector3 los, float cantDeg = 0f) => GunAt(_sightL, _frontL, at, local, los, cantDeg);
        private static Transform3D GunAt(Vector3 sightL, Vector3 frontL, Vector3 at, Vector3 local, Vector3 los, float cantDeg)
        {
            Vector3 up = new Vector3(Mathf.Sin(Mathf.DegToRad(cantDeg)), Mathf.Cos(Mathf.DegToRad(cantDeg)), 0f);
            Basis b = Aligned(los, up) * Aligned(frontL - sightL, Vector3.Up).Inverse();
            return new Transform3D(b, at - b * local);
        }

        /// <summary>
        /// The hip pose: the rear sight at `at`, the BORE through the crosshair
        /// Converge metres out. `pull` is what the reach pull still adds to the
        /// whole gun afterwards, so the line is drawn from where the gun ends
        /// up. `pitch` tips the muzzle down off that line (rig tuning; 0).
        /// </summary>
        internal static Transform3D HipAt(Vector3 sightL, Vector3 frontL, Vector3 boreL, Vector3 at, Vector3 pull, float cantDeg, float pitch)
        {
            Vector3 target = new Vector3(0f, 0f, -Converge) - pull, from = at;
            Transform3D gun = default;
            for (int i = 0; i < 3; i++)   // the bore is a few cm off the sight: where it is depends on the turn
            {
                gun = GunAt(sightL, frontL, at, sightL, new Basis(Vector3.Right, -pitch) * (target - from), cantDeg);
                from = gun * boreL;
            }
            return gun;
        }

        /// <summary>Degrees between the hip gun's bore and the crosshair, as posed for a gun with these sockets (Boot's self-test).</summary>
        internal static float HipMiss(Vector3 sightL, Vector3 frontL, Vector3 boreL, bool pistol, float reach)
        {
            Vector3 hs = pistol ? HoldSightPistol : HoldSight, pull = HipReachDir * reach;
            Transform3D g = HipAt(sightL, frontL, boreL, new Vector3(hs.X, hs.Y, -(pistol ? HoldDepthPistol : HoldDepthRifle)), pull,
                pistol ? HipCantPistol : HipCantRifle, Mathf.DegToRad(pistol ? HipPitchPistol : HipPitchRifle));
            Vector3 muzzle = g * boreL + pull;
            return Mathf.RadToDeg((g.Basis * (frontL - sightL)).AngleTo(new Vector3(0f, 0f, -Converge) - muzzle));
        }

        private static float Ease(float w) => w * w * (3f - 2f * w);

        /// <summary>
        /// Weapon-first (Phase 27): the gun's whole transform, by code, every
        /// frame -- hip (rear sight at HoldSight, the bore converged on the
        /// crosshair), aimed (the line of sight down the view, rear sight
        /// SightDistance ahead), lowered (the hip pose turned down and left
        /// about its rear sight), eased between; then the reload cant, the recoil
        /// kick, sway and bob. No clip moves it. HandIk then puts the hands on it.
        /// </summary>
        private double _inspectStart = -10;
        public void Inspect() => _inspectStart = Clock.Now;

        private void PoseWeapon(Vector2 sway = default, Vector3 bob = default)
        {
            if (_fpHeld == null || !GodotObject.IsInstanceValid(_fpHeld) || !_fpHeld.IsInsideTree() || _cls.StartsWith("_melee")) return;
            bool pistol = _cls == "_pistol";
            float kick = _kick;
            Vector3 hs = pistol ? HoldSightPistol : HoldSight;
            var sightHip = new Vector3(hs.X, hs.Y, -(pistol ? HoldDepthPistol : HoldDepthRifle));
            Transform3D hip = HipAt(_sightL, _frontL, _boreL, sightHip, HipReachDir * _reachHip, pistol ? HipCantPistol : HipCantRifle, Mathf.DegToRad(pistol ? HipPitchPistol : HipPitchRifle));
            // Hip recoil: back and climbing about the eye.
            hip = new Transform3D(SwayBasis(Vector2.Zero, kick / KickMetres * KickPitchDeg), new Vector3(0f, 0f, kick)) * hip;
            // Aimed (was AlignToForearm.Aim): nudged up and back by the kick.
            Vector3 fwd = Vector3.Forward, up = Vector3.Up;
            // The line of sight through the eye (framing pass: it ran 1.2 cm
            // under it, which sat the whole sight picture 3 % of the height
            // under the crosshair -- rear notch 73 px, front post 28 px at 1080p).
            Transform3D aim = GunAt(fwd * ((pistol ? SightDistancePistol : SightDistanceRifle) - kick),
                _adsSightL ?? _sightL, fwd + up * kick * 1.2f);   // Phase 32: an optic's sight line (SetAdsSight)
            Vector3 rear = hip * _gripL;   // the pivot of the lowered and sprint poses (arms pass 3: the pistol too -- its low ready tips about the hands)
            Basis lower = new Basis(Vector3.Up, Mathf.DegToRad(pistol ? PLowerYawDeg : LowerYawDeg)) * new Basis(Vector3.Right, -Mathf.DegToRad(pistol ? PLowerPitchDeg : LowerPitchDeg));
            Transform3D low = new Transform3D(lower, rear - lower * rear + up * (pistol ? PLowerLift : LowerLift)) * hip;
            Transform3D pose = hip.InterpolateWith(aim, Ease(_adsW)).InterpolateWith(low, Ease(_lowW));
            if (_sprW > 0f)
            {
                Basis run = new Basis(Vector3.Up, Mathf.DegToRad(pistol ? PSprintYawDeg : SprintYawDeg)) * new Basis(Vector3.Right, -Mathf.DegToRad(pistol ? PSprintPitchDeg : SprintPitchDeg))
                    * new Basis(Vector3.Forward, Mathf.DegToRad(pistol ? PSprintRollDeg : SprintRollDeg));
                pose = pose.InterpolateWith(new Transform3D(run, rear - run * rear + up * (pistol ? PSprintLift : SprintLift)) * hip, Ease(_sprW));
            }
            // Reload (task 4): the gun drops and cants about its grip along
            // its curve, and the left hand's target travels the magazine
            // path in the gun's own frame (HandIk.Grab) -- on IK all the way.
            float ru = ReloadU();
            if (ru >= 0f && _reloadPath != null)
            {
                _reloadPath.Gun(ru, out Vector3 off, out Basis turn);
                Vector3 g = pose * _gripL;
                pose = new Transform3D(turn, g - turn * g + off) * pose;
            }
            if (_fpIk != null) _fpIk.Grab[1] = ru >= 0f && _reloadPath != null ? _reloadPath.Hand(ru) : null;
            // The pistol's lowered and sprint turns bend its wrists past 70 on
            // the clip's elbows: there its elbows go all the way to straight.
            if (_fpIk != null && pistol) _fpIk.Straight = Mathf.Lerp(PistolElbowStraight, 1f, Mathf.Max(Ease(_lowW), Ease(_sprW)));
            // The reach pull: aimed, straight back down the sight line; at the
            // hip back AND down and left toward the support shoulder (framing
            // pass: the high hip pose pulled straight back put char.ubc's grip
            // 9 cm from the eye and folded its right wrist to 88 deg).
            float aw = Ease(_adsW);
            pose = new Transform3D(SwayBasis(sway, 0f), bob + HipReachDir * (_reachHip * (1f - aw)) + Vector3.Back * (_reachAim * aw)) * pose;
            float inspection = (float)(Clock.Now - _inspectStart) / 1.6f;
            if (inspection >= 0 && inspection < 1 && pistol && ru < 0)
            {
                float t = Mathf.Sin(inspection * Mathf.Pi);
                float weight = t * t * (1 - aw);
                var turn = Basis.FromEuler(new Vector3(.14f, .62f, -.32f) * weight);
                pose = new Transform3D(turn * pose.Basis, pose.Origin + new Vector3(-.066f, .042f, 0) * weight);
            }
            if (pistol)
            {
                // Add muzzle lift about the wrist, keeping the grip in the firing hand.
                float shot = (float)(Clock.Now - _shotAt);
                float travel = shot < .035f ? Ease(shot / .035f) :
                    1 - Ease(Mathf.Clamp((shot - .035f) / .095f, 0, 1));
                float lift = shot < .05f ? Ease(shot / .05f) :
                    1 - Ease(Mathf.Clamp((shot - .05f) / .16f, 0, 1));
                var pitch = new Basis(Vector3.Right, .072f * lift * (1-.55f*aw));
                var pivot = pose * _gripL;
                pose = new Transform3D(pitch, pivot - pitch * pivot) * pose;
                if (_slide != null)
                {
                    // Pull and release the slide after a fresh cell seats.
                    float rack = ru is > .77f and < .89f ? Mathf.Sin((ru-.77f)*Mathf.Pi/.12f) : 0;
                    _slide.Position = Vector3.Back * (.021f * Mathf.Max(travel,rack));
                }
            }
            if (_cell != null && _reloadPath != null)
            {
                // Remove the used magazine in the support hand. Both magazines
                // pass below the frame during the swap, with an empty well between.
                bool extracting = ru is >= 0 and < .50f;
                _spentCell.Visible = extracting;
                _cell.Visible = ru < 0 || ru >= .54f;
                var moving = extracting ? _spentCell : _cell;
                var offset = Vector3.Zero;
                if (ru is > .32f and < .75f)
                {
                    var delta = _reloadPath.Hand(ru).Origin - _reloadPath.Hand(.32f).Origin;
                    float down = Mathf.Max(0,-delta.Y);
                    float free = Ease(Mathf.Clamp((down-.055f)/.038f,0,1));
                    // Convert gun-space displacements to the GLB parent's frame.
                    var local = moving.GetParent<Node3D>().GlobalBasis.Inverse() * (_fpHeld.GlobalBasis * delta);
                    offset = new Vector3(local.X*free,-down,Mathf.Lerp(down*(_cls == "_pistol" ? .287f : .1f),local.Z,free));
                }
                moving.Position = offset;
                // An extension or a pull ring goes with the magazine it is on.
                if (WeaponMods.Fitted(_fpHeld, "magazine") is Node3D part && WeaponMods.Socket(_fpHeld, "magazine") is Node3D well)
                    part.Position = WeaponMods.RelTo(_fpHeld, well).Origin + _fpHeld.GlobalBasis.Inverse() * (moving.GetParent<Node3D>().GlobalBasis * offset);
            }
            _fpHeld.GlobalTransform = _eye.GlobalTransform * pose;
        }

        // ---- blades (task 4): weapon-first, swung by curves ----------------

        /// <summary>The blade in camera space with its grip at `p` and its frame (+Z grip -> tip, +Y edge) `r`.</summary>
        private Transform3D BladeAt(Vector3 p, Basis r)
        {
            Basis b = r * _bladeL.Inverse();
            return new Transform3D(b, p - b * _gripL);
        }

        /// <summary>
        /// The blade's ready pose for this frame, before sway and bob: the
        /// class's guard (SwingTable.Ready), turned down and right when a
        /// wall is close (lowered), laid back toward the shoulder when
        /// sprinting, eased between; pulled toward the eye by the reach.
        /// </summary>
        private (Vector3 p, Basis r) BladeBase()
        {
            (Vector3 p, Vector3 d) = SwingTable.Guard(_cls);
            // Lowered (a wall ahead): the fist dropped 12 cm, the blade tipped
            // forward off upright. Pose anatomy pass: tip down and forward
            // (0.25, -0.35, -0.90) bent the wrist 46-70 toward the little finger.
            if (_lowW > 0f)
                (p, d) = Lean((p, d), (p + TV("BLowP", new Vector3(0.0f, -0.12f, 0f)), TV("BLowD", new Vector3(-0.25f, 0.80f, -0.55f))), Ease(_lowW));
            // Sprinting: the blade back over the right shoulder, the grip a little lower.
            if (_sprW > 0f)
                (p, d) = Lean((p, d), (p + new Vector3(0.03f, -0.05f, 0.03f), new Vector3(0.35f, 0.80f, 0.30f)), Ease(_sprW));
            p += new Vector3(0f, 0f, _reachHip);
            return (p, SwingTable.Pose(p, d, _knuckleB));
        }

        private static (Vector3, Vector3) Lean((Vector3 p, Vector3 d) a, (Vector3 p, Vector3 d) b, float w) =>
            (a.p.Lerp(b.p, w), a.d.Normalized().Slerp(b.d.Normalized(), w));

        private static (Vector3, Basis) Blend((Vector3 p, Basis r) a, (Vector3 p, Basis r) b, float w) =>
            (a.p.Lerp(b.p, w), new Basis(a.r.GetRotationQuaternion().Slerp(b.r.GetRotationQuaternion(), w)));

        private void PoseBlade(Vector2 sway, Vector3 bob)
        {
            if (_fpHeld == null || !GodotObject.IsInstanceValid(_fpHeld) || !_fpHeld.IsInsideTree()) return;
            (Vector3 p, Basis r) pose = BladeBase();
            float u = SwingU();
            if (u >= 0f)
                // From where the blade was when the swing began (the sheet: the
                // guard) through the table's keys to this frame's ready pose.
                pose = _swing.Eval(u, _swingLen, _freezeU >= 0f ? pose : _swingStart, pose);
            _bladeLast = pose;
            var sw = new Transform3D(SwayBasis(sway, 0f), bob);
            // Pose anatomy pass: the blade spun about its own axis (the hand
            // with it) to where the arm holds it with the least wrist bend and
            // forearm roll (HandIk.ArmCost). The tables' roll lines the
            // knuckles up with a GUESSED forearm, which wound the real one
            // 140-180 degrees (fp sheet, 2026-12-19).
            float spin = BladeSpin(pose, sw);
            pose = (pose.p, pose.r * new Basis(new Vector3(0f, 0f, 1f), Mathf.DegToRad(spin)));
            Transform3D t = sw * BladeAt(pose.p, pose.r);
            _fpHeld.GlobalTransform = _eye.GlobalTransform * t;
            if (_fpIk == null) return;
            // Each elbow is sent back down the forearm line the hand's turn
            // was chosen for (square to the blade), so the wrist stays straight.
            Vector3 dC = (t.Basis * _bladeL.Z).Normalized(), gripC = t * _gripL, foreC = t * _foreFrameL.Origin;
            // Pose anatomy pass: no pole -- HandIk's elbow search (Straight)
            // picks the elbow that asks least of the wrist and the forearm's roll.
            _fpIk.Pole[0] = _fpIk.Pole[1] = null;
            // A two-hander's left hand turns round the haft so its knuckles
            // carry on from its forearm (a round haft: any turn is a valid
            // hold; human.py's own two-handed swings turn it up to +-60). The
            // right hand needs none: the blade's roll is chosen for it
            // (SwingTable.Roll), and turning it too measured worse (the turn
            // moves the wrist, which moves the forearm it was aimed at).
            _fpIk.Grab[1] = _cls == "_melee2h" ? OnHaft(1, t, _foreFrameL, _knuckleL) : null;
        }

        private float _bladeSpin;
        private bool _bladeSpinSet;
        private const float SpinStep = 5f, SpinWindow = 40f, SpinPrefer = 0.02f, SpinSteady = 0.05f;

        /// <summary>
        /// The spin (degrees about the blade's own axis) whose hold asks least
        /// of the arms (HandIk.ArmCost, both hands on a two-hander), searched
        /// in a window round last frame's (a full turn when a hold begins), a
        /// little pull toward no spin and toward the last frame's, so it moves
        /// smoothly through a swing.
        /// </summary>
        private float BladeSpin((Vector3 p, Basis r) pose, Transform3D sw)
        {
            if (_fpIk == null || !_fpIk.Active || !_fpIk.Held) return 0f;
            bool two = _cls == "_melee2h";
            float lo = _bladeSpinSet ? _bladeSpin - SpinWindow : -180f, hi = _bladeSpinSet ? _bladeSpin + SpinWindow : 170f, step = _bladeSpinSet ? SpinStep : 10f;
            float best = float.PositiveInfinity, at = _bladeSpin;
            for (float th = lo; th <= hi + 1e-3f; th += step)
            {
                Transform3D t = sw * BladeAt(pose.p, pose.r * new Basis(new Vector3(0f, 0f, 1f), Mathf.DegToRad(th)));
                Transform3D wt = _eye.GlobalTransform * t;
                float c = _fpIk.ArmCost(0, wt) + SpinPrefer * Mathf.Abs(Mathf.Wrap(th, -180f, 180f)) + (_bladeSpinSet ? SpinSteady * Mathf.Abs(th - _bladeSpin) : 0f);
                if (two) c += _fpIk.ArmCost(1, wt, OnHaft(1, t, _foreFrameL, _knuckleL));
                if (c < best) { best = c; at = th; }
            }
            _bladeSpin = Mathf.Wrap(at, -180f, 180f);
            _bladeSpinSet = true;
            return _bladeSpin;
        }

        private const float HaftTurnMax = 150f;   // degrees either way: short of the half turn where the sign flips

        /// <summary>
        /// A blade's socket frame (`socket`, weapon frame) turned about the
        /// haft by the angle that brings that hand's knuckles (`k`, weapon
        /// frame, as the hold has them) nearest the forearm line its elbow is
        /// sent along (SwingTable.ElbowFor).
        /// </summary>
        private Transform3D? OnHaft(int side, Transform3D t, Transform3D socket, Vector3? k)
        {
            if (k is not Vector3 kl) return null;
            Vector3 at = socket.Origin, axis = _bladeL.Z.Normalized();
            Vector3 fc = SwingTable.ForearmSquare(t * at, t.Basis * _bladeL.Z, side == 1);
            Vector3 f = (t.Basis.Inverse() * fc).Normalized();
            Vector3 fp = f - axis * f.Dot(axis), kp = kl - axis * kl.Dot(axis);
            float th = 0f;
            if (fp.LengthSquared() > 1e-4f && kp.LengthSquared() > 1e-4f)
                th = Mathf.Clamp(kp.SignedAngleTo(fp, axis), -Mathf.DegToRad(HaftTurnMax), Mathf.DegToRad(HaftTurnMax));
            return new Transform3D(new Basis(axis, th) * socket.Basis, at);
        }

        // ---- empty hands (task 4): two fists on IK targets ------------------

        // Server-approved gather only. Keep the drill outside HoldFp: it is
        // never a weapon, never enables aim/fire and never moves the camera.
        private Node3D _drill, _drillBit;   // the bit is its own node on the working axis
        private string _drillAsset;
        private Node3D _reviewGrip, _rigDrill, _rigButton;
        private readonly Node3D[] _rigGauge = new Node3D[7];
        internal bool ComparingRig => _rigDrill != null && _reviewGrip != null && _fpIk != null;
        private Node3D _thumbPress, _miningButton;
        private Vector3 _buttonRest, _thumbRest;
        private float _press;
        private readonly Node3D[] _sideGauge = new Node3D[7];
        internal Node3D MiningEmitter { get; private set; }
        internal bool LaserOn => _reviewGrip != null && (_reviewGrip.Visible || (ComparingRig && _rigDrill.Visible)) &&
            _drilling && _workRemaining > 0 && _press >= .8f;
        internal bool ShowReviewGrip { get; set; }
        internal void PrepareReviewGrip()
        {
            if (_reviewGrip != null || !_assets.Has("review.rivet")) return;
            if (_assets.Has("review.rig"))
                _assets.Attach("review.rig", _fp, model =>
                {
                    _rigDrill = model;
                    _rigButton = AssetRegistry.FindNode(model, "MiningButton");
                    for (int i = 0; i < _rigGauge.Length; i++)
                        _rigGauge[i] = AssetRegistry.FindNode(model, "Charge" + i);
                    model.Visible = false;
                    AssetRegistry.SetLayers(model, _layers);
                    FpOverride(model);
                    foreach (var mesh in AssetRegistry.Descendants<GeometryInstance3D>(model))
                        mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
                });
            _assets.Attach("review.rivet", _fp, model =>
            {
                _reviewGrip = model;
                _thumbPress = AssetRegistry.FindNode(model, "ThumbPress");
                if (_thumbPress != null) _thumbRest = _thumbPress.Position;
                _miningButton = AssetRegistry.FindNode(model, "MiningButton");
                MiningEmitter = AssetRegistry.FindNode(model, "muzzle");
                for (int i = 0; i < _sideGauge.Length; i++)
                {
                    _sideGauge[i] = AssetRegistry.FindNode(model, "Charge" + i);
                    if (_sideGauge[i] != null) _sideGauge[i].Visible = false;
                }
                if (_miningButton != null) _buttonRest = _miningButton.Position;
                model.Visible = false;
                AssetRegistry.SetLayers(model, _layers);
                FpOverride(model);
                foreach (var mesh in AssetRegistry.Descendants<GeometryInstance3D>(model))
                    mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            });
        }
        private Vector3 _drillGrip;
        /// <summary>What empty hands do at a node: bare, or the crowbar levering a wreck / struck end first into rock.</summary>
        public enum BarWork { None, Pry, Strike }
        private bool _drilling;
        private BarWork _barWork;
        private Node3D _bar, _barFrame;   // the model; the frame the hands hold (+Z right hand -> working end)
        private Vector3 _barRear, _barFront;
        private Transform3D _barIn;       // the model in that frame
        private float _workRemaining, _workElapsed, _workWeight;
        // Only the offline playtest driver sets this to compare held tool poses.
        internal bool PlaytestToolReady { get; set; }

        /// <summary>The hands work for `seconds`: with the drill whose model id is `drill`, the crowbar, or bare.</summary>
        public void StartGather(float seconds, string drill, BarWork bar = BarWork.None)
        {
            if (_kind != HoldKind.Fists || DownedArms || !float.IsFinite(seconds)) return;
            _assembling = false;
            _workRemaining = seconds;
            _workElapsed = 0f;
            _drilling = drill != null;
            ReleaseBar();
            _barWork = _drilling ? BarWork.None : bar;
            if (_barWork != BarWork.None && _bar == null)
            {
                _assets.Attach("prop.prybar", _fp, model =>
                {
                    model.Visible = false;
                    var grip = AssetRegistry.FindNode(model,"grip");
                    var fore = AssetRegistry.FindNode(model,"fore");
                    if (grip == null || fore == null) { model.QueueFree(); return; }
                    _bar = model;
                    _barRear = model.ToLocal(grip.GlobalPosition);
                    _barFront = model.ToLocal(fore.GlobalPosition);
                    AssetRegistry.SetLayers(model,_layers);
                    FpOverride(model);
                    foreach (GeometryInstance3D mesh in AssetRegistry.Descendants<GeometryInstance3D>(model))
                        mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
                });
            }
            if (!_drilling || _drillAsset == drill) return;
            _drill?.QueueFree();     // another drill is worn now
            _drill = _drillBit = null;
            _drillAsset = drill;
            _assets.Attach(drill, _fp, model =>
            {
                if (_drillAsset != drill) { model.QueueFree(); return; }
                model.Visible = false;
                Node3D grip = AssetRegistry.FindNode(model, "grip");
                if (grip == null) { model.QueueFree(); return; }
                _drillGrip = model.ToLocal(grip.GlobalPosition);
                _drill = model;
                _drillBit = AssetRegistry.FindNode(model, "bit");
                AssetRegistry.SetLayers(model, _layers);
                FpOverride(model);
                foreach (GeometryInstance3D mesh in AssetRegistry.Descendants<GeometryInstance3D>(model))
                    mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            });
        }

        private bool _assembling;
        public void StartAssembly(float seconds)
        {
            StartGather(seconds, null);
            _assembling = true;
        }

        public void StopGather() => _workRemaining = 0f;

        private void ResetGather()
        {
            _workWeight = _workRemaining = 0f;
            if (_drill != null) _drill.Visible = false;
            if (_reviewGrip != null)
            {
                _reviewGrip.Visible = false;
                if (_rigDrill != null) _rigDrill.Visible = false;
                if (_fpIk != null) _fpIk.MiningFrame = null;
                _press = 0;
                if (_fpModel != null) _fpModel.Visible = true;
            }
            ReleaseBar();
            if (_barGripped && _fpIk != null) _fpIk.Grab[0] = null;
            _barGripped = false;
        }

        private void AdvanceGather(float dt)
        {
            if (_kind != HoldKind.Fists || DownedArms)
            {
                ResetGather();
                return;
            }
            _workRemaining = Mathf.Max(0f, _workRemaining - dt);
            if (_workRemaining > 0f) _workElapsed += dt;
            float rest = PlaytestToolReady && _drilling ? .82f : 0f;
            _workWeight = Mathf.MoveToward(_workWeight, _workRemaining > 0f ? 1f : rest, dt / (_barWork != BarWork.None ? 0.36f : 0.22f));
            if (_drill != null) _drill.Visible = _drilling && _workWeight > 0f;
            if (_reviewGrip != null)
            {
                // Use the accepted gather duration. Take up the gap before
                // depressing the switch, then let it spring back on release.
                bool working = _drilling && _workRemaining > 0;
                _press = Mathf.MoveToward(_press, working ? 1 : 0, dt / (working ? .16f : .21f));
                float squeeze = Ease(_press);
                if (_thumbPress != null && _miningButton != null)
                {
                    _thumbPress.Rotation = new Vector3(0, -.065f*squeeze, 0);
                    _thumbPress.Position = _thumbRest + new Vector3(.0076f,-.001f,-.005f)*squeeze;
                    _miningButton.Position = _buttonRest + Vector3.Right * (.0048f*Mathf.Max(0, 2*squeeze-1));
                }
                float fraction = _workElapsed / Mathf.Max(.001f, _workElapsed + _workRemaining);
                for (int i = 0; i < _sideGauge.Length; i++)
                    if (_sideGauge[i] != null)
                        _sideGauge[i].Visible = working && i < Mathf.CeilToInt(fraction * _sideGauge.Length);
                if (ComparingRig)
                {
                    if (_rigButton != null && _miningButton != null) _rigButton.Position = _miningButton.Position;
                    for (int i = 0; i < _rigGauge.Length; i++)
                        if (_rigGauge[i] != null) _rigGauge[i].Visible = _sideGauge[i]?.Visible == true;
                    _fpIk.MiningFrame = null;
                }
                bool holding = (ShowReviewGrip || ComparingRig) && _drill != null && _drill.Visible;
                bool useRig = holding && ComparingRig && ShowReviewGrip;
                if (_rigDrill != null) _rigDrill.Visible = useRig;
                _reviewGrip.Visible = holding && !useRig;
                if (holding) _drill.Visible = false;
                if (_fpModel != null) _fpModel.Visible = !holding || useRig;
            }
            // The fists drop out of the view, the bar comes up in the hands:
            // the hold changes while neither shows.
            bool inHand = _barWork != BarWork.None && _bar != null && _workWeight > BarSwap;
            if (inHand && !_barHeld) GripBar();
            else if (!inHand) ReleaseBar();
            if (_workWeight <= 0f && _barGripped && _fpIk != null) { _fpIk.Grab[0] = _fpIk.Grab[1] = null; _barGripped = false; }
        }

        // The working drill in its fist: how far the handle's middle sits over the palm, and the turn
        // (degrees, camera axes) that lays the fist of fp_unarmed round an upright handle.
        private static readonly float DrillUp = T("DrillUp", 0.024f);
        private static readonly Vector3 DrillTurn = TV("DrillTurn", new Vector3(0f, 0f, -45f));
        internal bool Prying => _barHeld && _barWork == BarWork.Pry;
        private bool _barGripped;   // the drill's fist is on Grab[0]
        private bool _barHeld;
        private const float BarSwap = 0.35f;   // of _workWeight: the fists are down, the bar takes the hands
        // The way each palm faces (camera axes). Levering: right over the bar,
        // left under it. Striking: both over it, the thumbs toward each other.
        private static readonly Vector3 PalmR = TV("BarPalmR", new Vector3(0f, -1f, 0f)), PalmL = TV("BarPalmL", new Vector3(0f, 1f, 0f)),
            StrikePalmR = TV("StrikePalmR", new Vector3(0f, -1f, 0f)), StrikePalmL = TV("StrikePalmL", new Vector3(0f, -.8f, -.9f));

        /// <summary>Both hands close round the bar: the two-handed blades' hold (fingers and palm empties), each hand turned about the shaft.</summary>
        private void GripBar()
        {
            AnimationPlayer ap = FpPlayer();
            if (_fpIk == null || ap == null) return;
            // Levering, the claw is the working end; striking, the chisel is.
            bool pry = _barWork == BarWork.Pry;
            // Striking, both sit back toward the claw, so the end that hits shows.
            Vector3 right = pry ? _barRear : _barFront.Lerp(_barRear, StrikeHandR), left = pry ? _barFront : _barFront.Lerp(_barRear, StrikeHandL);
            if (_barFrame == null)
            {
                _barFrame = new Node3D { Name = "BarFrame" };
                _fp.AddChild(_barFrame);
                // The blades' sockets sit in their weapon frame so.
                _barFrame.AddChild(new Node3D { Name = "grip", Basis = Frame.ModelFlip });
                _barFrame.AddChild(new Node3D { Name = "fore", Basis = Frame.ModelFlip });
            }
            _barFrame.GetNode<Node3D>("fore").Position = Vector3.Back * left.DistanceTo(right);
            Basis inv = Aligned(left - right, Vector3.Up).Inverse();
            _barIn = new Transform3D(inv, -(inv * right));
            _fpIk.Grab[0] = _fpIk.Grab[1] = null;
            _fpIk.Active = _fpIk.Reference(_fpModel, ap.GetAnimation(CharacterAnim.Clip(ap, "fp_idle", "_melee2h")), _barFrame, "melee2h");
            _fpIk.WeightR = _fpIk.WeightL = 1f;
            _fpIk.Straight = BladeElbowStraight;
            _fpIk.KeepUnder = false;
            _palmR = _fpIk.PalmOf(0) ?? Vector3.Down;
            _palmL = _fpIk.PalmOf(1) ?? Vector3.Up;
            _bar.Visible = true;
            _barHeld = true;
        }
        private Vector3 _palmR, _palmL;   // as the blades' hold has them, bar frame

        private void ReleaseBar()
        {
            if (!_barHeld) return;
            _barHeld = false;
            if (_bar != null) _bar.Visible = false;
            if (_fpIk == null) return;
            _fpIk.Grab[0] = _fpIk.Grab[1] = null;
            _fpIk.Pole[1] = null;
            if (_kind == HoldKind.Fists) HoldFists(FpPlayer());
        }

        // Keep the debris on the work surface. The rendered hand prop is in a
        // separate first-person depth range, so project its tip out to the part.
        internal Vector3 PryContact(Vector3 surface)
        {
            if (!_barHeld || _workWeight < .97f) return surface;
            Vector3 eye = _eye.GlobalPosition;
            Vector3 tip = _bar.ToGlobal(_barWork == BarWork.Pry ? new Vector3(.023f,-.070f,0) : new Vector3(-.591f,-.015f,0));
            Vector3 along = (tip-eye).Normalized();
            float depth = (surface-eye).Dot(along);
            if (depth <= 0) return surface;
            return surface + (eye + depth*along - surface).LimitLength(.38f);
        }

        /// <summary>One lever of the claw: seat it, load the shaft round its heel, break free, reset. The bar's model in camera space.</summary>
        private Transform3D PryPose()
        {
            float phase = Mathf.PosMod(_workElapsed,1.12f) / 1.12f;
            float load = Mathf.SmoothStep(.16f,.68f,phase) - Mathf.SmoothStep(.73f,1f,phase);
            float lift = Mathf.SmoothStep(.67f,.79f,phase) - Mathf.SmoothStep(.79f,1f,phase);
            var pivot = new Vector3(-.095f + .025f*lift, .074f + .017f*lift, -.697f + .044f*lift);
            var shaft = new Basis(Vector3.Up,-.71f-.25f*load)
                * new Basis(Vector3.Back,-.30f-.24f*load);
            return new Transform3D(shaft * Frame.ModelFlip,pivot);
        }

        private static readonly Vector3 StrikeShoulderL = TV("StrikeShoulderL", new Vector3(-.26f,-.34f,.02f)), StrikeElbowL = TV("StrikeElbowL", new Vector3(-.60f,-.55f,-.10f));
        private static readonly float StrikeHandL = T("StrikeHandL", .5f), StrikeHandR = T("StrikeHandR", -.1f);
        internal const float StrikeSeconds = .95f, StrikeAt = .56f;   // one blow, and when in it the steel meets the rock
        private static readonly Vector3 StrikeR = TV("StrikeR", new Vector3(.17f,-.155f,-.43f)), StrikeDir = TV("StrikeDir", new Vector3(-.60f,.30f,-.75f));

        /// <summary>One blow with the straight end: drawn back and up, driven into the rock, a short rebound. The bar's frame in camera space.</summary>
        private Transform3D StrikePose()
        {
            float phase = Mathf.PosMod(_workElapsed,StrikeSeconds) / StrikeSeconds;
            float back = Mathf.SmoothStep(0f,.40f,phase) * (1f - Mathf.Pow(Mathf.Clamp((phase-.45f)/(StrikeAt-.45f),0f,1f),2f));
            float hit = phase < StrikeAt ? 0f : Mathf.Exp(-(phase-StrikeAt)*16f) * Mathf.Sin((phase-StrikeAt)*38f);
            var d = StrikeDir.Normalized();
            Vector3 at = StrikeR - d * (.12f*back + .022f*hit) + new Vector3(.02f,.045f,0f) * back;
            var turn = new Basis(Vector3.Right, .30f*back + .035f*hit);
            return new Transform3D(Aligned(turn * d, Vector3.Up), at);
        }

        /// <summary>Seconds since the steel last met the rock; negative when no blow has landed.</summary>
        internal float SinceBlow => !_barHeld || _barWork != BarWork.Strike || _workWeight < .97f || _workElapsed < StrikeAt * StrikeSeconds ? -1f
            : Mathf.PosMod(_workElapsed - StrikeAt * StrikeSeconds, StrikeSeconds);

        private void PoseBar(Transform3D frame)
        {
            float up = Ease(Mathf.Clamp((_workWeight-BarSwap) / (1f-BarSwap),0f,1f));
            bool pry = _barWork == BarWork.Pry;
            Transform3D held = pry ? PryPose() * _barIn.AffineInverse() : StrikePose();
            held.Origin += Vector3.Down * (.46f * (1f-up));
            Transform3D world = _eye.GlobalTransform * frame * held;
            _barFrame.GlobalTransform = world;
            _bar.GlobalTransform = world * _barIn;
            Transform3D? Turned(string socket, Vector3 palm, Vector3 want, bool reversed = false)
            {
                // The blades' hold has both index fingers toward the tip; an overhand left has its little finger there.
                Basis hand = reversed ? new Basis(Vector3.Up, Mathf.Pi) : Basis.Identity;
                // Turned about the shaft until the palm faces `want`: a round bar takes a hand at any angle.
                Vector3 to = (held.Basis.Inverse() * want).Slide(Vector3.Back), from = (hand * palm).Slide(Vector3.Back);
                float th = to.LengthSquared() > 1e-5f && from.LengthSquared() > 1e-5f ? from.SignedAngleTo(to, Vector3.Back) : 0f;
                return new Transform3D(new Basis(Vector3.Back, th) * hand * Frame.ModelFlip, _barFrame.GetNode<Node3D>(socket).Position);
            }
            _fpIk.Grab[0] = Turned("grip", _palmR, pry ? PalmR : StrikePalmR);
            _fpIk.Grab[1] = Turned("fore", _palmL, pry ? PalmL : StrikePalmL, reversed: !pry);
        }

        private void GatherPose(ref Vector3 right, ref Vector3 left, Transform3D frame)
        {
            float w = Ease(_workWeight);
            if (_assembling)
            {
                float press = .5f - .5f * Mathf.Cos(8 * _workElapsed);
                right += new Vector3(-.075f, .065f - .045f * press, -.04f) * w;
                left += new Vector3(.062f, .026f, -.055f) * w;
                return;
            }
            if (_barWork != BarWork.None && _bar != null)
            {
                Vector3 down = Vector3.Down * (.34f * Ease(Mathf.Clamp(_workWeight / BarSwap,0f,1f)));
                right += down;
                left += down;
                return;
            }
            if (!_drilling)
            {
                // Alternate reach and pull, preserving the palm orientation
                // from fp_unarmed. Coordinates in metres in the eye frame.
                float stroke = Mathf.Sin(5f * _workElapsed);
                right += new Vector3(-0.026f, 0.026f, -0.038f) * ((1f - stroke) * w);
                left += new Vector3(0.022f, 0.033f, -0.044f) * ((1f + stroke) * w);
                return;
            }
            // A steady feed with shallow axial vibration. Lower the drill
            // past the bottom of the frame on release rather than popping.
            right += new Vector3(-0.01f, 0.015f, -0.045f + 0.004f * Mathf.Sin(28f * _workElapsed)) * w;
            left += new Vector3(0.054f, 0.033f, -0.05f) * w;
            if (_drill == null) return;
            if (_drillBit != null && _workRemaining > 0f) _drillBit.Rotation = new Vector3(0f, 0f, -40f * _workElapsed);
            // The Rivet review tool hangs below a horizontal carry handle.
            if (PlaytestToolReady) right += new Vector3(.022f, .073f, -.035f) * w;
            Basis aim = Basis.FromEuler(new Vector3(0.075f, 0.23f, 0f)) * Frame.ModelFlip;
            // A held tool travels with the hand. The normal stow motion would
            // otherwise lift the handle through the fingers on channel start.
            float drop = PlaytestToolReady ? .031f : .32f * (1f - w);
            Vector3 at = right + new Vector3(0f, -drop, 0f);
            _drill.GlobalTransform = _eye.GlobalTransform * frame * new Transform3D(aim, at + Vector3.Up * DrillUp - aim * _drillGrip);
            if (_reviewGrip == null && _fpIk != null)
            {
                var toFists = _fists.GlobalTransform.AffineInverse() * _eye.GlobalTransform * frame;
                var axes = toFists.Basis.Orthonormalized();
                var turn = Basis.Identity.Slerp(Basis.FromEuler(DrillTurn * (Mathf.Pi / 180f)), w);
                _fpIk.Grab[0] = new Transform3D(axes * turn * axes.Inverse(), toFists * right);
                _barGripped = true;
            }
            if (_reviewGrip != null)
            {
                // Keep both palms on their sockets through the feed and recoil.
                float feed = _workRemaining > 0 ? .003f * Mathf.Sin(32 * _workElapsed) : 0;
                var pose = Basis.FromEuler(new Vector3(.045f, .32f, -.045f)) * Frame.ModelFlip;
                var palm = new Vector3(.184f, -.084f, -.438f + feed) + (right - FistR) * .45f;
                _reviewGrip.GlobalTransform = _eye.GlobalTransform * frame * new Transform3D(pose, palm - pose * _drillGrip);
                if (ComparingRig && _rigDrill.Visible)
                {
                    _rigDrill.GlobalTransform = _reviewGrip.GlobalTransform;
                    _fpIk.MiningFrame = _rigDrill.GlobalTransform * new Transform3D(Frame.ModelFlip, Vector3.Zero);
                    _fpIk.MiningPress = Ease(_press);
                    left = new Vector3(-.21f, -.39f, -.18f);
                }
            }
        }


        private void PoseFists(Vector2 sway, Vector3 bob)
        {
            if (_fists == null || !IsInstanceValidNode(_fists)) return;
            var t = new Transform3D(SwayBasis(sway, 0f), bob + new Vector3(0f, 0f, _reachHip));
            Vector3 fr = FistR, fl = FistL;
            if (DownedArms)
            {
                // Crawling: each hand reaches ahead and pulls back in turn (the bob's phase).
                float c = Mathf.Sin(_downPhase) * _downMove;
                fr = FistDownR + new Vector3(0f, 0f, -DownStroke * c);
                fl = FistDownL + new Vector3(0f, 0f, DownStroke * c);
            }
            else if (_barHeld) { PoseBar(t); return; }
            else if (_workWeight > 0f) GatherPose(ref fr, ref fl, t);
            if (_fists.GetNodeOrNull<Node3D>("grip") is Node3D r) r.GlobalPosition = _eye.GlobalTransform * (t * fr);
            if (_fists.GetNodeOrNull<Node3D>("fore") is Node3D l) l.GlobalPosition = _eye.GlobalTransform * (t * fl);
        }

        /// <summary>
        /// Once a frame. `speed` is the body's actual speed from the
        /// simulation, not the input: bobbing on input alone keeps bobbing
        /// while you walk into a wall. `aheadClear` is the distance to the
        /// nearest obstruction along the view (Blocked).
        /// </summary>
        public void Tick(Vector2 lookDelta, float speed, float dt, bool aiming, float aheadClear, Vector3 move = default, float? rise = null)
        {
            AdvanceGather(dt);
            AdvanceSwap(dt);
            if (Swims || Sim.Move.HandsBusy(Move)) _lowered = true;
            else if (_lowered) _lowered = aheadClear < RaiseAt;
            else _lowered = aheadClear < LowerAt;
            // Only a gun aims (a blade or empty hands never set the aim bit: Boot GunplayInput).
            bool gun = _kind == HoldKind.Gun && Armed;
            bool ads = aiming && gun && !_lowered && !Swapping && (_cls != "_pistol" || ReloadU() < 0);
            _aiming = ads;

            float scale = ads ? AdsSway : 1f;
            Vector2 swayTo = (-lookDelta / Mathf.Max(dt, 1e-3f) * SwayPerPxS).Clamp(-Vector2.One * SwayMax, Vector2.One * SwayMax) * scale;
            _sway = _sway.Lerp(swayTo, 1f - Mathf.Exp(-SwaySmoothing * dt));
            // Eased: a bob dropped to nothing in the frame you stop was a jump (-uiMotion `stop`).
            _moving = Mathf.Lerp(_moving, Mathf.Clamp(speed / 4.5f, 0f, 1f), 1f - Mathf.Exp(-6f * dt));
            float moving = _moving;
            if (DownedArms)
            {
                float k = Mathf.Clamp(speed / CharacterAnim.CrawlClipSpeed, 0f, 1.5f);
                _downPhase += dt * Mathf.Tau / 1.3f * k;
                _downMove = Mathf.Lerp(_downMove, Mathf.Min(k, 1f), 1f - Mathf.Exp(-6f * dt));
            }
            _bobPhase += dt * BobSpeed * moving;
            // Cosmetic walk cycle only. Keep sight alignment, aim transitions and kick intact.
            float walkScale=ReducedMotion && !ads && _adsW<=0 ? .15f : 1;
            var bob = new Vector3(Mathf.Cos(_bobPhase), -Mathf.Abs(Mathf.Sin(_bobPhase)), 0f) * BobAmount * moving * scale * walkScale + Vector3.Down * (SwapDrop * Ease(_swapW));
            _kick = Mathf.Lerp(_kick, 0f, 1f - Mathf.Exp(-18f * dt));

            _adsW = Mathf.MoveToward(_adsW, ads ? 1f : 0f, dt / (0.18f * AdsTimeScale));   // 0.18 s in or out (Phase 32: × ads_time / 0.25)
            _lowW = Mathf.MoveToward(_lowW, _lowered && Armed ? 1f : 0f, dt / 0.25f);
            // A blade swings straight out of its sprint pose (the swing curve
            // starts from wherever the blade is), so only a gun waits on GunUp.
            _sprW = Mathf.MoveToward(_sprW, (Sprinting || _sheetSprint) && Armed && !ads && !_lowered ? 1f : 0f, dt / 0.2f);   // 0.2 s in or out
            // Last frame's reach (HandIk.Short) steers it: in when an arm is
            // short, back out (never past the pose) when there is slack. One
            // value per pose, blended as the pose is, so aiming in and out
            // carries the pull with it instead of chasing it a frame late.
            // Blades and fists use the hip value.
            float shortBy = (_fpIk != null && _fpIk.Active ? _fpIk.Short + ReachSlack : -1f) * (1f - Mathf.Exp(-30f * dt));
            // Framing pass: never let the hip pull relax while a pose that
            // needs less of it (sprint, lowered, a reload) is up -- coming back
            // to the hip, the support hand was a frame short (char.ubc 4-6 cm
            // at 7 fps) while the pull caught up again.
            if (_sprW > 0f || _lowW > 0f || _reloadLen > 0) shortBy = Mathf.Max(shortBy, 0f);
            // Arms pass 4: and when it does relax, at most ReachRelax m/s -- the
            // pull a reload built up let go in one frame at its end (the gun
            // jumped 4.8 cm out, char.ubc sidearm: a reload pop of 8.7).
            if (_fpIk != null && _fpIk.Active) shortBy = Mathf.Max(shortBy, -ReachRelax * dt);
            float a = Ease(_adsW);
            _reachHip = Mathf.Clamp(_reachHip + shortBy * (1f - a), 0f, 0.15f);
            _reachAim = Mathf.Clamp(_reachAim + shortBy * a, 0f, 0.15f);

            _eye.Fov = Mathf.Lerp(_eye.Fov, ads ? (AdsFovOverride > 0f ? AdsFovOverride : AdsFov) : BaseFov, 1f - Mathf.Exp(-12f * dt));   // Phase 32: a scope's zoom

            PoseFp(_sway, bob, 0f);   // the held thing takes the kick itself
            PlaceShoulders(_sway, bob);
            switch (_kind)
            {
                case HoldKind.Gun: PoseWeapon(_sway, bob); break;
                case HoldKind.Blade: PoseBlade(_sway, bob); break;
                case HoldKind.Fists: PoseFists(_sway, bob); break;
            }
            _fpAnim?.Drive(ads, _lowered && gun);

            // Same speed the arms bob on, so your legs and your gun cannot
            // disagree about whether you are moving.
            _bodyAnim?.Air(rise);
            if (_bodyAnim != null) _bodyAnim.Move = Move;
            _bodyAnim?.Drive(speed, false, false, move);

            Node3D tipNode = MuzzleOverride != null && IsInstanceValidNode(MuzzleOverride) ? MuzzleOverride : _fpMuzzle;   // Phase 32: a muzzle device's own tip
            if (tipNode != null && IsInstanceValidNode(tipNode))
            {
                _muzzle.GlobalPosition = tipNode.GlobalPosition;
                _muzzle.GlobalBasis = tipNode.GlobalBasis.Orthonormalized();
            }
            PlaceOrbit();
        }

        /// <summary>
        /// The rig's `-uiFpOrbit`: (yaw, pitch in degrees, distance in m) of a
        /// camera circling the held weapon's grip (the right hand mount when
        /// nothing is held), in the view's frame -- yaw 0 from behind the
        /// eye, 90 from the right, 180 from the front; pitch above 0 from
        /// above, -90 from below. It draws only the first-person layer
        /// (arms and gun) and becomes the current camera, so a shot shows
        /// how the hands close on the weapon. Null: off.
        /// </summary>
        public Vector3? Orbit;
        public bool OrbitFore;   // circle the weapon's `fore` (the support hand) instead of its grip
        private Camera3D _orbitCam;

        private void PlaceOrbit()
        {
            if (Orbit is not Vector3 o) return;
            if (_orbitCam == null)
            {
                _orbitCam = new Camera3D { Name = "FpOrbit", Fov = 40f, Near = 0.01f, CullMask = _layers };
                _eye.AddChild(_orbitCam);
                // Its own rig-layer light, above and right of it as Boot's is of
                // the eye: seen from the side, the eye's light leaves it black.
                _orbitCam.AddChild(new OmniLight3D
                {
                    // Layers too: a camera's cull mask culls lights by their own layers.
                    Name = "FpOrbitLight", LightEnergy = 2.5f, OmniRange = 3f, LightCullMask = _layers, Layers = _layers, ShadowEnabled = false,
                    Position = new Vector3(0.35f, 0.25f, 0.1f),
                });
            }
            Node3D fore = OrbitFore && _fpHeld != null && IsInstanceValidNode(_fpHeld) ? AssetRegistry.FindNode(_fpHeld, "fore") : null;
            Node3D pivotN = fore != null ? fore : _fpGrip != null && IsInstanceValidNode(_fpGrip) ? _fpGrip
                : _fpModel != null ? AssetRegistry.FindNode(_fpModel, "hand.r") : null;
            Basis view = _eye.GlobalBasis.Orthonormalized();
            Vector3 pivot = pivotN != null ? pivotN.GlobalPosition : _eye.GlobalPosition - view.Z * 0.3f;
            Vector3 off = view * (new Basis(Vector3.Up, Mathf.DegToRad(o.X)) * new Basis(Vector3.Right, -Mathf.DegToRad(o.Y)) * new Vector3(0f, 0f, o.Z));
            Vector3 up = Mathf.Abs(o.Y) > 80f ? -view.Z : view.Y;   // straight above or below: the view's forward is up
            _orbitCam.LookAtFromPosition(pivot + off, pivot, up);
            _orbitCam.Current = true;
        }

        private static bool IsInstanceValidNode(Node n) => GodotObject.IsInstanceValid(n) && n.IsInsideTree();

        /// <summary>
        /// Stands the body at the player's feet, facing where the body faces —
        /// which is NOT where the camera looks. Pitch belongs to the head; a
        /// body that pitches with the view lies on its back when you look up.
        /// </summary>
        public void Place(Vec3 feet, Vec3 facing) => EntityViews.Place(_body, feet, facing);

        /// <summary>
        /// Distance along `fwd` from `eye` to the nearest collider or the
        /// ground, up to `reach`; +∞ when clear. Boxes by a slab test in
        /// their own frame (+5 cm), spheres by ray-sphere, terrain sampled at
        /// the reach point. Game-side only: the shared Sim colliders are the
        /// C40 reference and stay untouched.
        /// </summary>
        public static float Blocked(Vector3 eye, Vector3 fwd, float reach, Collider[] colliders, TerrainField terrain)
        {
            const float margin = 0.05f;
            float best = float.PositiveInfinity;
            foreach (Collider c in colliders ?? Array.Empty<Collider>())
            {
                Vector3 centre = Frame.Draw(c.Center);
                if ((centre - eye).Length() > reach + (float)Math.Max(c.Half.X, Math.Max(c.Half.Y, c.Half.Z)) + 1f) continue;
                float t;
                if (c.Kind == ColliderKind.Sphere)
                {
                    float r = (float)c.Half.X + margin;
                    Vector3 oc = eye - centre;
                    float b = oc.Dot(fwd), cc = oc.Dot(oc) - r * r, disc = b * b - cc;
                    if (disc < 0) continue;
                    t = -b - Mathf.Sqrt(disc);
                    if (t < 0) t = cc < 0 ? 0 : float.PositiveInfinity;
                }
                else
                {
                    var q = new Quaternion((float)c.Rot.X, (float)c.Rot.Y, (float)c.Rot.Z, (float)c.Rot.W);
                    Basis inv = new Basis(q).Inverse();
                    Vector3 o = inv * (eye - centre), d = inv * fwd;
                    Vector3 h = new Vector3((float)c.Half.X, (float)c.Half.Y, (float)c.Half.Z) + Vector3.One * margin;
                    float tmin = 0f, tmax = reach;
                    bool hit = true;
                    for (int i = 0; i < 3 && hit; i++)
                    {
                        if (Mathf.Abs(d[i]) < 1e-6f) { if (Mathf.Abs(o[i]) > h[i]) hit = false; continue; }
                        float t1 = (-h[i] - o[i]) / d[i], t2 = (h[i] - o[i]) / d[i];
                        if (t1 > t2) (t1, t2) = (t2, t1);
                        tmin = Mathf.Max(tmin, t1); tmax = Mathf.Min(tmax, t2);
                        if (tmin > tmax) hit = false;
                    }
                    if (!hit) continue;
                    t = tmin;
                }
                if (t <= reach) best = Mathf.Min(best, t);
            }
            if (terrain != null)
            {
                Vec3 p = Frame.Where(eye + fwd * reach);
                if (terrain.SampleRadius(p.Normalized()) > p.Length) best = Mathf.Min(best, reach);
            }
            return best;
        }
    }

    /// <summary>
    /// The first-person base pose (task 4): one static `fp_*` pose per state
    /// under HandIk -- it gives the spine, the shoulders, the elbows' bend
    /// (HandIk's pole) and the fingers; the hands themselves are always on
    /// IK (the gun, the blade, the fists' targets). No gait, fire, reload or
    /// swing clip is played in first person any more: the weapon moves by
    /// code and by the curves in SwingTable / ReloadPath.
    /// </summary>
    public sealed class FirstPersonAnim
    {
        private readonly AnimationPlayer _player;
        private string _current;
        public bool Armed;
        /// <summary>Hold family suffix, as CharacterAnim.Class.</summary>
        public string Class = "";

        private FirstPersonAnim(AnimationPlayer player)
        {
            _player = player;
            CharacterAnim.Mix(_player);
            foreach (string name in _player.GetAnimationList())
                _player.GetAnimation(name).LoopMode =
                    CharacterAnim.OneShot(name) ? Animation.LoopModeEnum.None : Animation.LoopModeEnum.Linear;
        }

        public static FirstPersonAnim For(Node model)
        {
            foreach (AnimationPlayer ap in AssetRegistry.Descendants<AnimationPlayer>(model))
                return ap.HasAnimation("fp_idle") ? new FirstPersonAnim(ap) : null;
            return null;
        }

        /// <summary>The base pose: unarmed beats lowered beats aiming beats the hip.</summary>
        public static string Pick(bool armed, bool aiming, bool lowered) =>
            !armed ? "fp_unarmed" : lowered ? "fp_lower" : aiming ? "fp_ads" : "fp_idle";

        public void Drive(bool aiming, bool lowered)
        {
            string want = CharacterAnim.Clip(_player, Pick(Armed, aiming, lowered), Class);
            if (want == _current || !_player.HasAnimation(want)) return;
            // The same 0.18 s as the gun's own ease to the sight (Tick): a
            // shorter blend set the arms' shoulders at the sight while the gun
            // was still at the hip, out of the support hand's reach on
            // char.ubc (2 cm short for a frame at 5 fps).
            _player.Play(want, 0.18);
            _current = want;
        }
    }

    /// <summary>
    /// A gun's reload as two authored curves over the reload's fraction u
    /// (task 4), normalised to the weapon's reload_time:
    ///  - the GUN, in camera space about its grip: it drops, tips its muzzle
    ///    up and in and rolls its top away so the magazine side faces the
    ///    eye; a jolt as the magazine comes out, a push up as the new one
    ///    goes in, a slap, then back;
    ///  - the LEFT HAND's socket, in the gun's own frame: off `fore`, to the
    ///    magazine, down and away (out), the lowest point (the swap), back up
    ///    under the well (in), a slap, and back to `fore`.
    /// The magazine is the gun's `mag` node when it has one; else a point off
    /// `grip` taken from art/tools/gun_holds.py (the rifle's magazine box
    /// under the receiver, the pistol's cell in its grip base).
    /// </summary>
    internal sealed class ReloadPath
    {
        private PoseKey[] _gun, _hand;
        private Basis _foreB;
        public bool FromNode;

        private static Quat Q(Basis b) { Quaternion q = b.Orthonormalized().GetRotationQuaternion(); return new Quat(q.X, q.Y, q.Z, q.W); }
        private static Basis B(Quat q) => new Basis(new Quaternion((float)q.X, (float)q.Y, (float)q.Z, (float)q.W).Normalized());
        private static Vec3 V(Vector3 v) => new Vec3(v.X, v.Y, v.Z);
        private static Vector3 G(Vec3 v) => new Vector3((float)v.X, (float)v.Y, (float)v.Z);

        /// <summary>Camera-space gun key: offset (x right, y up, z back) and pitch (nose up), yaw (muzzle left), roll (+ = top to the left), degrees.</summary>
        private static PoseKey GunKey(double u, float x, float y, float z, float pitch, float yaw, float roll) =>
            new PoseKey(u, new Vec3(x, y, z), Q(new Basis(Vector3.Up, Mathf.DegToRad(yaw)) * new Basis(Vector3.Right, Mathf.DegToRad(pitch))
                * new Basis(Vector3.Back, Mathf.DegToRad(roll))));

        // The left hand's turn (deg) off the fore-end grip while it has the
        // magazine: about the bore, against the gun's roll; and while it is
        // out under the gun, turned less and pitched about the gun's left
        // axis. Chosen from seven tries by the rig's wrist reading
        // (fp: wrist=): char.player at the magazine 13-43, out 108-113;
        // char.ubc out 87-98 (the hand is under the frame's bottom edge then).
        // Framing pass: with the elbows sent to the straightest-wrist point
        // (HandIk.Straight) the whole reload measures at most 60-90 (left; char.player.f 90, char.player 72, char.ubc 64)
        // on all four bodies (-uiMotion wristL), so the turns stand.
        private const float MagTurn = 70f, OutTurn = 30f, OutPitch = -45f;
        public static ReloadPath For(bool pistol, Vector3 grip, Transform3D fore, Vector3 los, Vector3? magNode)
        {
            Vector3 fwd = los.Normalized(), up = Vector3.Up, left = up.Cross(fwd).Normalized();
            Vector3 down = -up, back = -fwd;
            // The point the hand wraps: the magazine body just under the well.
            Vector3 mag = magNode ?? (pistol ? grip + down * 0.068f + back * 0.006f : grip + down * 0.035f + fwd * 0.125f);
            Vector3 f = fore.Origin;
            float k = pistol ? 0.65f : 1f;   // the pistol's hand travels less
            // At the magazine the hand turns about the bore against the gun's
            // roll (the fore-end grip, turned, would bend the wrist past 100).
            Quat atMag = Q(new Basis(fwd, Mathf.DegToRad(MagTurn)));
            Quat outQ = Q(new Basis(left, Mathf.DegToRad(OutPitch)) * new Basis(fwd, Mathf.DegToRad(OutTurn)));
            PoseKey H(double u, Vector3 at, bool mag = true) => new PoseKey(u, V(at), mag ? atMag : Quat.Identity);
            PoseKey O(double u, Vector3 at) => new PoseKey(u, V(at), outQ);
            var r = new ReloadPath { FromNode = magNode.HasValue, _foreB = fore.Basis.Orthonormalized() };
            r._hand = new[]
            {
                H(0.00, f, false), H(0.10, f, false),
                H(0.26, mag + down * 0.01f * k + left * 0.01f * k),   // on the magazine
                H(0.32, mag),
                O(0.46, mag + (down * 0.15f + left * 0.06f + back * 0.03f) * k),   // out: down and away
                O(0.54, mag + (down * 0.19f + left * 0.09f + back * 0.05f) * k),   // the swap, lowest
                H(0.66, mag + (down * 0.07f + left * 0.02f) * k),   // the new one under the well
                H(0.73, mag + up * 0.005f),   // in
                H(0.78, mag + up * 0.015f),   // the slap
                H(0.83, mag), H(0.93, f, false), H(1.00, f, false),
            };
            if (pistol)
            {
                // Contact, straight extraction along the grip, reach to belt,
                // present the fresh magazine, seat it and return to the two-hand hold.
                r._hand = new[] {
                    H(0,f,false), H(.09,f,false), H(.24,mag + left*.012f + down*.012f),
                    H(.32,mag), H(.40,mag + down*.083f + back*.024f),
                    H(.45,mag + down*.122f + left*.035f + back*.041f),
                    O(.50,mag + down*.236f + left*.079f + back*.066f),
                    O(.54,mag + down*.236f + left*.105f + back*.072f),
                    H(.62,mag + down*.121f + left*.031f + back*.047f),
                    H(.67,mag + down*.083f + back*.024f),
                    H(.75,mag), H(.78,mag + up*.009f), H(.83,mag),
                    H(.94,f,false), H(1,f,false)
                };
            }
            // The gun comes UP into the view (the magazine sits under the
            // bottom edge at the hip), turns its muzzle up and in and rolls
            // its top away to the right, so the magazine side faces the eye.
            r._gun = pistol
                ? new[]
                {
                    GunKey(0.00, 0, 0, 0, 0, 0, 0),
                    // Framing pass: the hip pistol sits up in the view now, so
                    // the reload lifts it 2 cm, not 5 (it rose onto the crosshair).
                    GunKey(0.14, -0.03f, 0.02f, 0.02f, 14, 10, -25),
                    GunKey(0.32, -0.03f, 0.017f, 0.02f, 12, 10, -27),
                    GunKey(0.44, -0.03f, 0.01f, 0.02f, 13, 10, -28),   // the cell pulled: a jolt
                    GunKey(0.62, -0.03f, 0.015f, 0.02f, 12, 10, -27),
                    GunKey(0.74, -0.03f, 0.025f, 0.02f, 15, 10, -25),   // the new one pushed in
                    GunKey(0.79, -0.03f, 0.011f, 0.02f, 11, 10, -26),   // the slap
                    GunKey(0.89, -0.012f, 0.006f, 0.008f, 4, 3, -8),
                    GunKey(1.00, 0, 0, 0, 0, 0, 0),
                }
                : new[]
                {
                    // Framing pass: the hip gun already sits high with its left
                    // flank to the eye, so the reload lifts and turns it less
                    // (was up 7 cm, pitch 14, yaw 15, roll -35: the muzzle came
                    // up onto the crosshair and the receiver filled the view).
                    GunKey(0.00, 0, 0, 0, 0, 0, 0),
                    GunKey(0.12, -0.03f, 0.02f, 0.01f, 8, 10, -28),
                    GunKey(0.30, -0.03f, 0.015f, 0.01f, 7, 10, -30),
                    GunKey(0.44, -0.03f, 0.005f, 0.01f, 8, 10, -31),   // the magazine pulled: a jolt
                    GunKey(0.60, -0.03f, 0.01f, 0.01f, 7, 10, -30),
                    GunKey(0.74, -0.03f, 0.025f, 0.01f, 10, 10, -28),   // the new one pushed in
                    GunKey(0.79, -0.03f, 0.008f, 0.01f, 6, 10, -29),   // the slap
                    GunKey(0.89, -0.012f, 0.005f, 0.004f, 2, 3, -9),
                    GunKey(1.00, 0, 0, 0, 0, 0, 0),
                };
            return r;
        }

        /// <summary>The gun's camera-space offset and its turn about the grip at fraction u.</summary>
        public void Gun(float u, out Vector3 off, out Basis turn)
        {
            PoseCurve.Eval(_gun, u, out Vec3 p, out Quat q);
            off = G(p); turn = B(q);
        }

        /// <summary>The left hand's socket frame in the gun's own frame at fraction u (HandIk.Grab).</summary>
        public Transform3D Hand(float u)
        {
            PoseCurve.Eval(_hand, u, out Vec3 p, out Quat q);
            return new Transform3D(_foreB * B(q), G(p));
        }

        /// <summary>-selftest: the hand starts and ends on `fore` and the gun at rest (no pop at either end).</summary>
        public bool EndsOnFore(Vector3 fore) =>
            Hand(0f).Origin.DistanceTo(fore) < 1e-5f && Hand(1f).Origin.DistanceTo(fore) < 1e-5f
            && G(_gun[0].P).Length() < 1e-6f && G(_gun[_gun.Length - 1].P).Length() < 1e-6f;
    }

    /// <summary>
    /// A melee swing as an authored curve of the BLADE in camera space (task
    /// 4): grip position and the blade's frame (+Z grip -> tip, +Y the edge,
    /// which the hold empties put on the knuckles), keyed wind-up, strike,
    /// follow-through, recover. Keys are in seconds of the class's nominal
    /// interval; the swing runs over the weapon's real interval: shorter,
    /// everything scales; longer, the action keeps its seconds (the hit is
    /// the server's at the press, melee.go `swing`, so the blade must cross
    /// the view within ~0.2 s of it) and the recovery stretches. Each swing
    /// starts from where the blade was and ends on this frame's ready pose,
    /// so nothing pops at either end. The hands follow by HandIk.
    /// </summary>
    internal sealed class SwingTable
    {
        private readonly double _nominal;
        private readonly int _action;   // keys [0, _action) are the action (kept in seconds); the rest stretch
        private readonly (double t, Vector3 p, Vector3 d)[] _raw;   // grip and blade direction, camera space
        private readonly Basis[] _r;    // each key's blade frame, rolled for the hand that holds it (Bake)

        private SwingTable(double nominal, int action, (double, Vector3, Vector3)[] raw, Basis[] r = null)
        {
            _nominal = nominal; _action = action; _raw = raw;
            _r = r ?? Array.ConvertAll(raw, k => Roll(k.Item2, k.Item3, Vector3.Up));
        }

        /// <summary>A key: time (s), grip (x right, y up, z AHEAD) and the blade's direction in the same frame.</summary>
        private static (double, Vector3, Vector3) K(double t, float px, float py, float pz, float dx, float dy, float dz) =>
            (t, new Vector3(px, py, -pz), new Vector3(dx, dy, -dz));

        // Where the forearm comes from: the right shoulder in camera space
        // (the bodies' fp_idle_melee shoulders sit 0.25-0.30 m under the eye),
        // and an elbow guessed under and outside the shoulder-grip line.
        private static readonly Vector3 ShoulderR = new Vector3(0.19f, -0.29f, 0f);
        private static readonly Vector3 ShoulderL = new Vector3(-0.19f, -0.29f, 0f);
        // The right elbow off the shoulder-grip midpoint (out to the side).
        // Pose anatomy pass: under and a little outside, not winged (0.12 out,
        // 0.04 down rolled the hand for an elbow no relaxed arm holds).
        private static readonly Vector3 ElbowOutR = new Vector3(0.05f, -0.12f, 0f);
        /// <summary>The left forearm's line (elbow -> wrist), camera space, for a left hand at `at`.</summary>
        public static Vector3 ForearmL(Vector3 at)
        {
            Vector3 elbow = (ShoulderL + at) * 0.5f + new Vector3(-0.05f, -0.12f, 0f);
            return (at - elbow).Normalized();
        }
        public static Vector3 ForearmR(Vector3 grip) => Forearm(grip);
        private static Vector3 Forearm(Vector3 grip)
        {
            Vector3 elbow = (ShoulderR + grip) * 0.5f + ElbowOutR;
            return (grip - elbow).Normalized();
        }

        /// <summary>
        /// The blade frame (+Z along `d`) for a grip at `p`, rolled about the
        /// blade so the hand's knuckle line (`knuckle`, in the blade's frame)
        /// runs as near the forearm's line as the blade allows: a straight
        /// wrist is the one whose knuckles carry on from the forearm.
        /// </summary>
        private static Basis Roll(Vector3 p, Vector3 d, Vector3 knuckle)
        {
            Vector3 z = d.Normalized(), f = Forearm(p);
            Vector3 fp = f - z * f.Dot(z);
            if (fp.LengthSquared() < 1e-6f) fp = Vector3.Up - z * z.Y;
            Vector3 kp = knuckle - Vector3.Back * knuckle.Dot(Vector3.Back);
            if (kp.LengthSquared() < 1e-6f) kp = Vector3.Up;
            Basis to = Frame(z, fp), from = Frame(Vector3.Back, kp);
            return to * from.Inverse();
        }

        private static Basis Frame(Vector3 fwd, Vector3 up)
        {
            Vector3 z = fwd.Normalized(), x = up.Cross(z).Normalized();
            return new Basis(x, z.Cross(x), z);
        }

        /// <summary>This table with every key rolled for a hand whose knuckle line is `knuckle` in the blade's frame.</summary>
        public SwingTable Bake(Vector3 knuckle) =>
            new SwingTable(_nominal, _action, _raw, Array.ConvertAll(_raw, k => Roll(k.p, k.d, knuckle)));

        // The guard: grip low right, blade up and a little across and ahead.
        // A two-hander a little more central (both hands on it).
        private static readonly (Vector3, Vector3) Ready1 = (ViewModel.TV("Ready1P", new Vector3(0.15f, -0.20f, -0.50f)), ViewModel.TV("Ready1D", new Vector3(-0.25f, 0.95f, -0.15f)));
        private static readonly (Vector3, Vector3) Ready2 = (ViewModel.TV("Ready2P", new Vector3(0.10f, -0.18f, -0.48f)), ViewModel.TV("Ready2D", new Vector3(-0.20f, 0.95f, -0.20f)));

        public static (Vector3 p, Basis r) Ready(string cls, Vector3? knuckle = null)
        {
            var (p, d) = Guard(cls);
            return (p, Roll(p, d, knuckle ?? Vector3.Up));
        }

        /// <summary>The guard's grip and blade direction, camera space.</summary>
        public static (Vector3 p, Vector3 d) Guard(string cls) => cls == "_melee2h" ? Ready2 : Ready1;

        /// <summary>The blade frame for a grip at `p` and a blade along `d`, rolled for the hand (Roll).</summary>
        public static Basis Pose(Vector3 p, Vector3 d, Vector3 knuckle) => Roll(p, d, knuckle);

        /// <summary>
        /// Where to send an elbow (HandIk.Pole) for a hand at `at` on a blade
        /// along `d`: back down the forearm line Roll aimed the knuckles at
        /// (the natural forearm made square to the blade), so the arm IS
        /// that line and the wrist stays straight.
        /// </summary>
        public static Vector3 ElbowFor(Vector3 at, Vector3 d, bool left)
        {
            Vector3 z = d.Normalized(), f = left ? ForearmL(at) : Forearm(at);
            Vector3 fp = f - z * f.Dot(z);
            fp = fp.LengthSquared() > 1e-6f ? fp.Normalized() : f;
            return at - fp * 0.35f;
        }

        /// <summary>The left forearm's line for a left hand at `at` on a blade along `d`, square to the blade.</summary>
        public static Vector3 ForearmSquare(Vector3 at, Vector3 d, bool left)
        {
            Vector3 z = d.Normalized(), f = left ? ForearmL(at) : Forearm(at);
            Vector3 fp = f - z * f.Dot(z);
            return fp.LengthSquared() > 1e-6f ? fp.Normalized() : f;
        }

        // One-hander `attack`: a diagonal cut, upper right to lower left
        // through the middle of the view. Strike crosses the centre ~0.15 s in.
        private static readonly SwingTable Attack1 = new SwingTable(0.6, 3, new[] {
            K(0.10, 0.27f, -0.05f, 0.36f, 0.40f, 0.88f, 0.05f),   // wind-up: up and out to the right
            K(0.17, 0.08f, -0.10f, 0.42f, -0.80f, 0.35f, 0.48f),   // strike: across the centre
            K(0.27, -0.03f, -0.18f, 0.40f, -0.75f, -0.25f, 0.50f),   // follow-through: low left (framing pass: was y -0.25, under the frame)
            K(0.42, 0.10f, -0.17f, 0.40f, -0.30f, 0.75f, 0.40f) });   // recover

        // Two-hander `attack`: the same cut, heavier: higher wind-up, both hands.
        // Held closer than the one-hander: the left hand on the pommel side
        // must stay within the ready pose's reach (0.51 m from the left
        // shoulder) all the way through, or char.ubc's shorter arm falls
        // short at the strike (7 cm) and the follow-through (3 cm).
        private static readonly SwingTable Attack2 = new SwingTable(1.0, 3, new[] {
            K(0.14, 0.20f, -0.12f, 0.36f, 0.45f, 0.85f, 0.05f),   // wind-up (framing pass: was y -0.02 z 0.32; lower and a little further, the left forearm off the lens; z 0.42 left char.ubc's left hand short)
            K(0.24, -0.06f, -0.10f, 0.31f, -0.75f, 0.40f, 0.40f),   // strike (framing pass: was x 0.02 z 0.36; char.ubc's left hand fell short after it)
            K(0.38, -0.08f, -0.15f, 0.27f, -0.65f, -0.30f, 0.62f),   // follow-through (was y -0.23: under the frame; z kept near for char.ubc's left arm)
            K(0.65, 0.06f, -0.16f, 0.38f, -0.30f, 0.60f, 0.60f) });

        // `attack_spin` (a 360-degree weapon: the hammer): a flat sweep right to
        // left, head through the middle of the view, round past the left shoulder.
        private static readonly SwingTable Spin = new SwingTable(1.3, 4, new[] {
            K(0.18, 0.22f, -0.13f, 0.32f, 0.80f, 0.40f, 0.15f),   // wind-up: out to the right (framing pass: inboard, the hand in view)
            K(0.30, 0.14f, -0.12f, 0.42f, 0.35f, 0.25f, 0.90f),   // straight ahead
            K(0.40, -0.04f, -0.13f, 0.42f, -0.70f, 0.22f, 0.68f),   // past the centre
            K(0.55, -0.10f, -0.16f, 0.38f, -0.85f, 0.15f, 0.30f),   // follow-through, round to the left (still in view)
            K(0.85, 0.08f, -0.17f, 0.40f, -0.25f, 0.65f, 0.55f) });   // recover

        public static SwingTable For(string cls, string clip) =>
            clip == "attack_spin" ? Spin : cls == "_melee2h" ? Attack2 : Attack1;

        public static IEnumerable<(string cls, string clip, SwingTable t)> All()
        {
            foreach (string c in new[] { "_melee", "_melee2h" })
                foreach (string clip in new[] { "attack", "attack_spin" }) yield return (c, clip, For(c, clip));
        }

        private static Quat Q(Basis b) { Quaternion q = b.Orthonormalized().GetRotationQuaternion(); return new Quat(q.X, q.Y, q.Z, q.W); }
        private static Vec3 V(Vector3 v) => new Vec3(v.X, v.Y, v.Z);

        /// <summary>Seconds into a swing of `len` at which key i lands.</summary>
        private double At(int i, double len)
        {
            double t = _raw[i].t;
            if (len <= _nominal) return t * len / _nominal;
            double ta = _raw[_action - 1].t;
            return i < _action ? t : ta + (t - ta) * (len - ta) / (_nominal - ta);
        }

        /// <summary>The blade (grip, frame) at fraction u of a swing lasting `len`, from `from` to `to`.</summary>
        public (Vector3 p, Basis r) Eval(float u, double len, (Vector3 p, Basis r) from, (Vector3 p, Basis r) to)
        {
            var k = new PoseKey[_raw.Length + 2];
            k[0] = new PoseKey(0, V(from.p), Q(from.r));
            for (int i = 0; i < _raw.Length; i++) k[i + 1] = new PoseKey(At(i, len), V(_raw[i].p), Q(_r[i]));
            k[k.Length - 1] = new PoseKey(len, V(to.p), Q(to.r));
            PoseCurve.Eval(k, u * len, out Vec3 p, out Quat q);
            return (new Vector3((float)p.X, (float)p.Y, (float)p.Z),
                new Basis(new Quaternion((float)q.X, (float)q.Y, (float)q.Z, (float)q.W).Normalized()));
        }

        /// <summary>
        /// -selftest, from the guard back to the guard over `len`: the
        /// smallest angle (deg) between the view's centre line and the blade
        /// (grip to `length` along it) over the swing -- it must sweep through
        /// the middle of the view -- and the worst near-plane breach: a blade
        /// point closer than `near` ahead yet inside the view's cone (+ = a
        /// clip through the camera; must be &lt;= 0).
        /// </summary>
        public (float centreDeg, float nearBreach) Audit(string cls, double len, float length, float near, float tanX, float tanY)
        {
            float best = 180f, breach = float.NegativeInfinity;
            var ready = Ready(cls);
            for (int i = 0; i <= 200; i++)
            {
                var (p, r) = Eval(i / 200f, len, ready, ready);
                for (int j = 0; j <= 40; j++)
                {
                    Vector3 q = p + r.Z * (length * j / 40f);
                    float ahead = -q.Z;
                    if (ahead > 0.01f) best = Mathf.Min(best, Mathf.RadToDeg(Mathf.Atan2(new Vector2(q.X, q.Y).Length(), ahead)));
                    // Inside the view's cone and nearer than the near plane:
                    // the part of the cone there is |x| < tanX * near.
                    if (ahead < near && Mathf.Abs(q.X) < tanX * near && Mathf.Abs(q.Y) < tanY * near)
                        breach = Mathf.Max(breach, near - ahead);
                }
            }
            return (best, float.IsNegativeInfinity(breach) ? 0f : breach);
        }
    }
}
