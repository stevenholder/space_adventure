// Gap-fix rig tokens (2026-12-20), kept out of Rig.cs. Boot.OpenUiPanel's
// default case lands in Boot.Phase30.cs, which falls through to here.
//
//   -uiPanel equip=<item>+<item>+...,sheet   equip each item from the bag
//                           (SA_START must seed them) into its own slot, the
//                           REAL equip command, then open the sheet
//   -uiPanel aimat=<kind>:<m>  re-aim at the nearest <kind> that high above its feet (framing)
//   -uiPanel wornlog        print every other player's worn slots and the pieces hung on it
//   -uiPanel fireat=<npc def>:<aim height m>:<want> -uiUse none -uiUseWait 12
//                           face the nearest living <npc def>, aim that high
//                           above its feet and hold the trigger until a hit
//                           marker of kind <want> (stopped | pen | head) comes
//                           back from the SERVER's hit event, then stop and
//                           hold that very marker on screen for the shot
//                           (-uiUseWait is only the window the async needs)

using System.Collections.Generic;
using System.IO;
using Godot;
using SpaceAdventure.Net;
using Newtonsoft.Json.Linq;

namespace SpaceAdventure.Game
{
    public partial class Boot
    {
        private bool OpenGapsPanel(string name)
        {
            if (name.StartsWith("equip="))
            {
                foreach (string one in name.Substring("equip=".Length).Split('+'))
                {
                    string slot = _character.Defs.SlotOf(one);
                    if (slot == "accessory") slot = "accessory1";
                    if (string.IsNullOrEmpty(slot)) { GD.Print($"ui: equip: {one} has no slot"); continue; }
                    _net.Send(_character.EquipCmd(NextCmdSeq(), slot, one));
                    GD.Print($"ui: equip {one} -> {slot}");
                }
                return true;
            }
            if (name.StartsWith("aimat="))
            {
                // re-aim at the nearest <kind> (player | npc.* ...) that many metres above its feet
                string[] a = name.Substring("aimat=".Length).Split(':');
                float h = float.Parse(a[1], System.Globalization.CultureInfo.InvariantCulture);
                EntityView best = null; float bd = float.MaxValue;
                foreach (EntityView v in _views.All)
                    if (v.Root != null && v.Id != _net.EntityId && Match(v, a[0], KindOf(a[0])) && v.Root.GlobalPosition.DistanceSquaredTo(Eye) is float d && d < bd) { bd = d; best = v; }
                if (best != null) _fps.FaceToward(Eye, best.Root.GlobalPosition + best.Root.GlobalPosition.Normalized() * h);
                GD.Print($"ui: aimat {a[0]} {best?.Id} at {Mathf.Sqrt(bd):0.0} m, {h} m up");
                return true;
            }
            if (name == "mirrorlag") { _ = RigMirrorLag(); return true; }
            if (name == "wornlog")
            {
                // What the wire says every OTHER player wears, and what hangs on it.
                foreach (EntityView v in _views.All)
                    if (v.Id != _net.EntityId && (v.Type == EntityType.Player || v.Type == EntityType.Npc && v.Worn.Count > 0))
                        GD.Print($"ui: wornlog {v.Id} {v.Label}: worn [{string.Join(", ", System.Linq.Enumerable.Select(v.Worn, kv => kv.Key + "=" + kv.Value))}] hung [{string.Join(", ", v.WornNodes.Keys)}]");
                return true;
            }
            if (name.StartsWith("fireat="))
            {
                string[] a = name.Substring("fireat=".Length).Split(':');
                _ = RigFireAt(a[0], float.Parse(a[1], System.Globalization.CultureInfo.InvariantCulture), a[2]);
                return true;
            }
            return false;
        }

        /// <summary>
        /// -uiPanel mirrorlag: for 2 s, every frame, how far each worn piece's
        /// head / hand_r / foot_l bone's local rotation differs from the wearer's (deg)
        /// on every other player: a piece that lags the body shows here.
        /// </summary>
        private async System.Threading.Tasks.Task RigMirrorLag()
        {
            double until = Clock.Now + 2.0, worst = 0; string where = "";
            var per = new System.Collections.Generic.SortedDictionary<string, double>();
            int frames = 0;
            while (Clock.Now < until)
            {
                await ToSignal(GetTree(), SceneTree.SignalName.ProcessFrame);
                frames++;
                foreach (EntityView v in _views.All)
                {
                    if (v.Type != EntityType.Player || v.Id == _net.EntityId || v.Model == null) continue;
                    Skeleton3D body = null;
                    foreach (Skeleton3D sk in AssetRegistry.Descendants<Skeleton3D>(v.Model)) { body = sk; break; }
                    if (body == null) continue;
                    foreach (var kv in v.WornNodes)
                    {
                        if (kv.Value == null || !IsInstanceValid(kv.Value)) continue;
                        foreach (Skeleton3D own in AssetRegistry.Descendants<Skeleton3D>(kv.Value))
                            foreach (string bn in new[] { "head", "spine_02", "hand_r", "lowerarm_l", "foot_l", "calf_r" })
                            {
                                int a = BoneMirror.Find(body, bn), b = BoneMirror.Find(own, bn);
                                if (a < 0 || b < 0) continue;
                                // the local pose the mirror copies, as an angle: a piece a frame behind shows here
                                double d = Mathf.RadToDeg(body.GetBonePoseRotation(a).Normalized().AngleTo(own.GetBonePoseRotation(b).Normalized()));
                                string k = $"{kv.Key}/{bn}";
                                per[k] = System.Math.Max(per.TryGetValue(k, out double was) ? was : 0, d);
                                if (kv.Key != "hair" && d > worst) { worst = d; where = k; }
                            }
                    }
                }
            }
            GD.Print($"ui: mirrorlag worst {worst:0.00} deg at {where} over {frames} frames (hair is a head-bone rider: its other bones never move)");
            GD.Print($"ui: mirrorlag per piece/bone deg: {string.Join(" ", System.Linq.Enumerable.Select(per, kv => $"{kv.Key}={kv.Value:0.00}"))}");
        }

        private async System.Threading.Tasks.Task RigFireAt(string def, float height, string want)
        {
            await Wait(1.0); // an equip in the same -uiPanel list lands first
            _net.Send(Character.ReloadCmd(NextCmdSeq()));
            _rigAim = true; // down the sights: the DMR's hip spread misses a head at 25 m
            await Wait(0.6);
            double stopAt = Clock.Now + 40;
            int hits = 0;
            _combatFeed.OnMarker = (head, armored, stopped) =>
            {
                hits++;
                string kind = head ? "head" : stopped ? "stopped" : armored ? "pen" : "plain";
                GD.Print($"ui: fireat hit #{hits}: {kind} word=\"{_combatFeed.MarkerWord}\"");
                if (kind == want) { _rigFire = false; _combatFeed.HoldMarker(120); stopAt = 0; }
            };
            while (Clock.Now < stopAt)
            {
                EntityView tgt = null; float best = float.MaxValue;
                foreach (EntityView v in _views.All)
                {
                    if (v.Root == null || v.Dead || !Match(v, def, KindOf(def))) continue;
                    // in the open only: a grunt behind the camp wall eats every round
                    Vector3 at = v.Root.GlobalPosition + v.Root.GlobalPosition.Normalized() * height;
                    if (Sfx.Occluded(Eye, at, _colliders, _terrain)) continue;
                    float d = v.Root.GlobalPosition.DistanceSquaredTo(Eye);
                    if (d < best) { best = d; tgt = v; }
                }
                if (tgt == null) // none in the open: the nearest anyway (the server is the judge)
                    foreach (EntityView v in _views.All)
                        if (v.Root != null && !v.Dead && Match(v, def, KindOf(def)) && v.Root.GlobalPosition.DistanceSquaredTo(Eye) is float d2 && d2 < best) { best = d2; tgt = v; }
                if (tgt != null)
                {
                    Vector3 feet = tgt.Root.GlobalPosition;
                    _fps.FaceToward(Eye, feet + feet.Normalized() * height);
                    _rigFire = true;
                }
                await Wait(0.05);
            }
            _rigFire = false;
            _rigAim = false;
            _combatFeed.OnMarker = null;
            var seen = new System.Collections.Generic.SortedDictionary<string, int>();
            foreach (EntityView v in _views.All) if (v.Root != null) seen[v.Label + "@" + (int)v.Root.GlobalPosition.DistanceTo(Eye) / 10 * 10] = 1;
            GD.Print($"ui: fireat views: {string.Join(" ", seen.Keys)}");
            GD.Print($"ui: fireat done: {hits} hits, marker \"{_combatFeed.MarkerWord}\" held={_combatFeed.MarkerHeld}");
        }

        /// <summary>
        /// -selftest (gaps 10/11): every wearable piece in server/data/items.json
        /// hangs on each of the four player bodies with every bone resolved;
        /// every humanoid has boot geometry at its soles; feet show bare and
        /// hide only under boots that really hung. The bodies are loaded
        /// several times over, as the game does (a second instance of a
        /// model comes back with suffixed bone names).
        /// </summary>
        private static void ArmorAttachChecks(System.Action<string, bool> Check)
        {
            string items = Path.Combine(ProjectSettings.GlobalizePath("res://"), "..", "..", "server", "data", "items.json");
            if (!File.Exists(items)) { GD.Print($"armor: {items} not here (an export): attach checks skipped"); return; }
            var reg = new AssetRegistry(new StandardMaterial3D { VertexColorUseAsAlbedo = true });
            var stage = new Node3D();
            Node3D Load(string id) { Node3D m = null; reg.Attach(id, stage, x => m = x); return m; }
            Skeleton3D Skel(Node3D m) { foreach (Skeleton3D sk in AssetRegistry.Descendants<Skeleton3D>(m)) return sk; return null; }
            var pieces = new List<(string slot, string asset)>();
            foreach (JToken it in JObject.Parse(File.ReadAllText(items))["items"])
            {
                string slot = (string)it["slot"], asset = (string)it["asset"];
                if (asset != null && slot is "head" or "chest" or "legs" or "hands" or "feet" or "back") pieces.Add((slot, asset));
            }
            Check($"armor: items.json lists wearable pieces ({pieces.Count})", pieces.Count >= 15);
            foreach (string body in new[] { "char.player", "char.player.f", "char.ubc", "char.ubc.f" })
            {
                Load(body); Load(body);            // burn the first names: the game's bodies are rarely the first instance
                Node3D m = Load(body);
                Skeleton3D sk = Skel(m);
                var bad = new List<string>();
                foreach (var (slot, asset) in pieces)
                {
                    string id = reg.Has(asset + "@" + body) ? asset + "@" + body : asset;
                    Node3D piece = sk == null ? null : reg.AttachSkinned(id, sk);
                    Skeleton3D own = piece == null ? null : Skel(piece);
                    if (own == null || BoneMirror.Missing(own, sk) != null) bad.Add(id);
                }
                Check($"armor: every piece hangs on {body} with every bone resolved{(bad.Count > 0 ? " (failed: " + string.Join(", ", bad) + ")" : "")}", sk != null && bad.Count == 0);
            }
            foreach (string body in new[] { "char.player", "char.player.f", "char.ubc", "char.ubc.f", "npc.grunt", "npc.gunner", "npc.shopkeeper", "npc.dispatcher" })
            {
                float sole = float.MaxValue;
                foreach (MeshInstance3D mi in (Load(body) is Node3D lb ? AssetRegistry.Descendants<MeshInstance3D>(lb) : System.Array.Empty<MeshInstance3D>()))
                {
                    string[] names = reg.Surfaces(body, mi.Name);
                    for (int i = 0; names != null && mi.Mesh != null && i < mi.Mesh.GetSurfaceCount() && i < names.Length; i++)
                        if (names[i] == "boot")
                            foreach (Vector3 v in (Vector3[])mi.Mesh.SurfaceGetArrays(i)[(int)Mesh.ArrayType.Vertex]) sole = Mathf.Min(sole, v.Y);
                }
                Check($"feet: {body} has boot geometry down at its soles (lowest {(sole == float.MaxValue ? "none" : sole.ToString("0.000"))} m)", sole < 0.05f);
            }
            // Bare feet draw; boots that hang hide them; a piece that cannot hang hides nothing it would cover.
            Node3D b = Load("char.ubc");
            var worn = new Dictionary<string, string> { ["feet"] = "" };
            var drawn = new Dictionary<string, string>();
            var nodes = new Dictionary<string, Node3D>();
            bool Bare()
            {
                foreach (MeshInstance3D mi in AssetRegistry.Descendants<MeshInstance3D>(b))
                {
                    string[] names = reg.Surfaces("char.ubc", mi.Name);
                    for (int i = 0; names != null && i < mi.Mesh.GetSurfaceCount() && i < names.Length; i++)
                        if (names[i] == "boot") return mi.GetSurfaceOverrideMaterial(i) is not ShaderMaterial sm || !sm.Shader.Code.Contains("POSITION = vec4(2.0");
                }
                return false;
            }
            EntityViews.Dress(reg, x => x, b, worn, drawn, nodes);
            bool bare0 = Bare();
            worn["feet"] = "armor.boots.bulwark";
            EntityViews.Dress(reg, x => x, b, worn, drawn, nodes);
            Check("feet: bare feet draw; worn boots hang and hide the bare boot", bare0 && nodes.ContainsKey("feet") && !Bare());
            worn["feet"] = "";
            EntityViews.Dress(reg, x => x, b, worn, drawn, nodes);
            Check("feet: boots off, the feet draw again", Bare() && !nodes.ContainsKey("feet"));
            // Hair under a helmet: the helmet covers hair/hair, on a body that is not the first instance.
            foreach (string body in new[] { "char.player", "char.player.f", "char.ubc", "char.ubc.f",
                BodyBuild.Preset('B').Id, BodyBuild.Preset('C').Id, BodyBuild.Preset('D').Id })
            {
                Node3D h = Load(body);
                var hw = new Dictionary<string, string> { ["hair"] = "hair.long" };
                var hd = new Dictionary<string, string>(); var hn = new Dictionary<string, Node3D>();
                EntityViews.Dress(reg, x => x, h, hw, hd, hn);
                foreach (var (id, _) in UI.Characters.HairStyles)
                {
                    hw["hair"] = id == "hair.none" ? "" : id;
                    EntityViews.Dress(reg, x => x, h, hw, hd, hn);
                    Check($"hair: {id} on {body}", id == "hair.none" ? !hn.ContainsKey("hair")
                        : reg.Has(id + "@" + BodyBuild.Asset(body)) && hn.ContainsKey("hair"));
                }
                foreach (var style in new[] { "hair.fade", "hair.sweep", "hair.long" })
                {
                    hw["hair"] = style;
                    EntityViews.Dress(reg, x => x, h, hw, hd, hn);
                    var before = new List<(MeshInstance3D mesh, int index, Material original)>();
                    if (hn.TryGetValue("hair", out var hp))
                        foreach (var mi in AssetRegistry.Descendants<MeshInstance3D>(hp))
                            for (int i = 0; i < mi.Mesh.GetSurfaceCount(); i++)
                                before.Add((mi, i, mi.GetSurfaceOverrideMaterial(i)));
                    foreach (string helmet in new[] { "scout", "raider", "bulwark" })
                    {
                        hw["head"] = "armor.helmet." + helmet;
                        EntityViews.Dress(reg, x => x, h, hw, hd, hn);
                        Check($"hair: {helmet} covers all of {style} on {body}", before.Count > 0 &&
                            before.TrueForAll(s => s.mesh.GetSurfaceOverrideMaterial(s.index) is ShaderMaterial sm &&
                                sm.Shader.Code.Contains("POSITION = vec4(2.0")));
                        hw["head"] = "";
                        EntityViews.Dress(reg, x => x, h, hw, hd, hn);
                        Check($"hair: removing {helmet} restores {style} on {body}",
                            before.TrueForAll(s => s.mesh.GetSurfaceOverrideMaterial(s.index) == s.original));
                    }
                }
            }
            // An undersuit is a second skin over everything but head and hands, and comes off again without a trace.
            foreach (string body in new[] { "char.player", "char.player.f", BodyBuild.Preset('B').Id, BodyBuild.Preset('C').Id, BodyBuild.Preset('D').Id })
            {
                Node3D u = Load(body);
                string asset = BodyBuild.Asset(body);
                var arms = (MeshInstance3D)AssetRegistry.FindNode(u, "arms");
                int skin = System.Array.IndexOf(reg.Surfaces(asset, "arms"), "skin"), chest = System.Array.IndexOf(reg.Surfaces(asset, "chest"), "linen");
                int Tris() => arms.Mesh.SurfaceGetArrays(skin)[(int)Mesh.ArrayType.Index].AsInt32Array().Length / 3;
                bool Shirt() => ((MeshInstance3D)AssetRegistry.FindNode(u, "chest")).GetSurfaceOverrideMaterial(chest) is not ShaderMaterial;
                var uw = new Dictionary<string, string> { ["skin"] = "skin.07", ["under"] = "undersuit.standard" };
                var ud = new Dictionary<string, string>(); var un = new Dictionary<string, Node3D>();
                int bare = Tris();
                Color Hands() => arms.GetActiveMaterial(skin) is BaseMaterial3D hm ? hm.AlbedoColor : Colors.White;
                Color pale = Hands();
                EntityViews.Dress(reg, x => x, u, uw, ud, un);
                MeshInstance3D Part(string n) { foreach (var mi in AssetRegistry.Descendants<MeshInstance3D>(un["under"])) if (mi.Name.ToString().StartsWith(n)) return mi; return null; }
                bool hung = un.ContainsKey("under");
                Material grey = hung ? Part("chest").GetActiveMaterial(0) : null;
                int hands = Tris();
                Check($"undersuit: on {body} it hangs, hides the shirt and the arms but not the tinted hands ({hands} of {bare} skin triangles)",
                    hung && !Shirt() && hands > 500 && hands < bare && Hands() != pale);
                uw["under"] = "undersuit.tiger"; uw["feet"] = "armor.boots.scout";
                EntityViews.Dress(reg, x => x, u, uw, ud, un);
                Check($"undersuit: another pattern is another cloth on {body}, and boots hide its socks",
                    hung && Part("chest").GetActiveMaterial(0) != grey && !Part("feet").Visible && Tris() == hands);
                uw["under"] = uw["feet"] = "";
                EntityViews.Dress(reg, x => x, u, uw, ud, un);
                Check($"undersuit: off, {body} is as it was", !un.ContainsKey("under") && Shirt() && Tris() == bare);
            }
            // Gear on a built body: belly plates carry no leg, leg gear not the other leg. The belt lies on the hips and
            // turns with them (without the thighs it stood 5 cm off a seated back); a pouch hangs on it, all of one piece.
            foreach (char frame in "BCD")
            {
                string id = BodyBuild.Preset(frame).Id;
                Node3D built = Load(id);
                var gear = new Dictionary<string, Node3D>();
                EntityViews.Dress(reg, x => x, built, new() { ["chest"] = "armor.suit.scout", ["legs"] = "armor.legs.scout" }, new(), gear);
                int plates = 0, pouches = 0;
                string dragged = "", bent = "";
                foreach (Node3D piece in gear.Values)
                    foreach (MeshInstance3D mi in AssetRegistry.Descendants<MeshInstance3D>(piece))
                    {
                        string part = mi.Name;
                        bool thigh = part.StartsWith("thigh_"), pouch = part.Contains("__pouch");
                        if (!thigh && !pouch && !part.Contains("__belt") && !part.Contains("__abs")) continue;
                        if (pouch) pouches++; else plates++;
                        Skeleton3D sk = mi.GetNode<Skeleton3D>(mi.Skeleton);
                        for (int k = 0; k < mi.Mesh.GetSurfaceCount(); k++)
                        {
                            var a = mi.Mesh.SurfaceGetArrays(k);
                            int[] joints = a[(int)Mesh.ArrayType.Bones].AsInt32Array();
                            float[] shares = a[(int)Mesh.ArrayType.Weights].AsFloat32Array();
                            if (pouch) for (int i = 4; i < joints.Length; i++) if (joints[i] != joints[i % 4] || shares[i] != shares[i % 4]) { bent = $"{part} bends"; break; }
                            for (int i = 0; i < joints.Length; i++)
                            {
                                if (shares[i] < .001f) continue;
                                string bone = BoneMirror.Canon(sk.GetBoneName(mi.Skin.GetBindBone(joints[i])));
                                bool leg = bone.StartsWith("thigh_") || bone.StartsWith("calf_");
                                if (leg && !pouch && !part.Contains("__belt") && !(thigh && bone[bone.IndexOf('_') + 1] == part[6])) dragged = $"{part} by {bone}";
                            }
                        }
                    }
                Check($"armor: plates on {id} follow their own part of the body ({plates} plates, {pouches} pouches) {dragged}{bent}",
                    plates >= 5 && pouches >= 1 && dragged == "" && bent == "");
            }
            Check("bones: the generator's tails strip (hand_l_2, Root_2_2), the rig's numbers stay (spine_01)",
                BoneMirror.Canon("hand_l_2") == "hand_l" && BoneMirror.Canon("Root_2_2") == "Root" && BoneMirror.Canon("spine_01") == "spine_01" && BoneMirror.Canon("lowerarm_twist_01_l") == "lowerarm_twist_01_l");
            // Freed now, not queued: the selftest quits on this frame, and a
            // queued orphan tree (four bodies, every armor piece) was left to
            // the engine's exit teardown.
            stage.Free();
        }
    }
}
