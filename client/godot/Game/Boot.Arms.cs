// Arms pass 4 (2026-12-20): the downed bodies' clips and the rig's
// third-person camera on the LOCAL body. Kept out of Boot.cs, which calls
// ArmsFrame once a frame, after Phase31Frame and before the views render.
//
//   downed   every view's Downed from Phase 31's downed set: Entities plays
//            downed_idle / crawl / revive (human.py bakes them) instead of
//            the held death, and puts the weapon away while down.
//
// Rig:
//   -uiThird <yaw>:<pitch>:<dist>   hide the first-person arms and the local
//            body; draw a third-person stand-in of OUR body (-rigBody, -rigHold,
//            -rigWorn) where the predictor puts us, driven by our own speed,
//            swings (-uiSwing) and aim, and shoot it from a camera circling it
//            (yaw 0 behind / 90 its right / 180 front / 270 its left; pitch +
//            above; dist m; about its chest, -uiThirdAt <m> above the feet).
//   -uiThirdDowned                  the stand-in starts downed (downed_idle;
//            crawl with -uiThirdSpeed <m/s>: it drags itself forward that fast,
//            the predictor ignored)
//   -uiThirdMove <deg>              with -uiThirdSpeed: it moves this way off the way it
//            faces (90 its right, 180 backwards)
//   -uiThirdAim <deg>               it looks (and points its gun) that far up; the log's `gun=`
//            is what the barrel does
//   -uiThirdJump <secs>             it jumps that long after it appears, and every 2 s from then on
//   -uiThirdReload <secs>           it reloads that long after it appears, and every 3 s from then on
//   -uiThirdSwap <secs>:<item>      it takes that item in its hand (nothing: empty hands) that
//            long after it appears, and what it held before 3 s later, and so on
//   -uiThirdStrip <from>:<step>:<n>  with -uiShot x.png: also x_00.png, x_01.png ...,
//            n pictures step s apart, the first that long after it appears; from then on time runs
//            by the frame, so a slow machine draws every moment; the last one ends the run
//   -uiThirdRevive <secs>           ...and gets up (revive) that long after it appears
//   -uiThirdFps <secs>              rig: freeze the stand-in's clip that far in (a
//            still of a moving clip: downed_idle, crawl, revive frames)

using System;
using System.Globalization;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public partial class Boot
    {
        private const uint ThirdId = 0xFFFF_F0A1;
        private bool _thirdParsed;
        private Vector3? _third;        // yaw, pitch, dist
        private float _thirdAt = 1.1f;
        private EntityView _thirdView;
        private Camera3D _thirdCam;
        private OmniLight3D _thirdLight;
        private double _thirdLog;
        private bool _thirdDowned;
        private float _stripFrom, _stripStep; private int _stripLeft, _stripN; private bool _stripSlow;
        private float _thirdHeading, _thirdAim, _thirdJump = -1f, _thirdReload = -1f, _thirdSwap = -1f;
        private string _thirdOther = "";
        private Vector3 _thirdMove;
        private double _thirdBorn = -1, _thirdRevive = -1, _thirdFreeze = -1;
        private float _thirdSpeedOverride = -1f;
        private Vector3 _thirdLast;
        private bool _thirdHasLast, _thirdDressed, _thirdFrozen;
        private float _thirdSpeed, _thirdJitter;
        private int _thirdSwings;
        private Vec3 _thirdPos, _thirdFwd;

        /// <summary>Once a frame, after Phase31Frame, before the views render.</summary>
        private void ArmsFrame()
        {
            foreach (EntityView v in _views.All)
                v.Downed = _downedIds.Contains(v.Id) && !v.Dead;
            _viewModel.DownedArms = _selfDowned && _seat == 0;
            if (!_thirdParsed) ParseThird();
            if (_third != null) ThirdFrame();
        }

        private void ParseThird()
        {
            _thirdParsed = true;
            if (Arg("-uiThird") is not string s) return;
            string[] p = s.Split(':', ',');
            float F(int i, float d) => p.Length > i && float.TryParse(p[i], NumberStyles.Float, CultureInfo.InvariantCulture, out float x) ? x : d;
            _third = new Vector3(F(0, 135f), F(1, 10f), F(2, 2.2f));
            float G(string flag, float d) => Arg(flag) is string a && float.TryParse(a, NumberStyles.Float, CultureInfo.InvariantCulture, out float x) ? x : d;
            _thirdAt = G("-uiThirdAt", 1.1f);
            _thirdDowned = Flag("-uiThirdDowned");
            _thirdSpeedOverride = G("-uiThirdSpeed", -1f);
            _thirdRevive = G("-uiThirdRevive", -1f);
            _thirdHeading = G("-uiThirdMove", 0f);
            _thirdAim = G("-uiThirdAim", 0f);
            _thirdJump = G("-uiThirdJump", -1f);
            _thirdReload = G("-uiThirdReload", -1f);
            _thirdFreeze = G("-uiThirdFps", -1f);
            if (Arg("-uiThirdSwap")?.Split(':') is { Length: 2 } swap) (_thirdSwap, _thirdOther) = (float.Parse(swap[0], CultureInfo.InvariantCulture), swap[1]);
            if (Arg("-uiThirdStrip")?.Split(':') is { Length: 3 } strip)
            {
                float N(int i) => float.Parse(strip[i], CultureInfo.InvariantCulture);
                (_stripFrom, _stripStep, _stripLeft) = (N(0), N(1), (int)N(2));
            }
            _viewModel.RigThird = true;
            GD.Print($"rig: third person {_third.Value} at {_thirdAt} m, downed={_thirdDowned} speed={_thirdSpeedOverride} revive={_thirdRevive}");
        }

        private void ThirdFrame()
        {
            _viewModel.ArmsVisible = false;
            _viewModel.BodyVisible = false;
            if (!_worldBuilt || !_viewModel.BodyReady || _rigBody != null) return;   // -rigBody first
            double now = Clock.Now;
            State st = _predictor.State;
            if (_thirdView == null)
            {
                _thirdPos = _predictor.Smooth.Pos;
                _thirdFwd = st.Facing;
                _thirdView = _views.SpawnLocalDemo(ThirdId, EntityType.Player, "rig\0" + SelfBody, _thirdPos, _thirdFwd);
                _thirdBorn = now;
                GD.Print($"rig: third-person stand-in {SelfBody}");
            }
            EntityView v = _thirdView;
            if (v.Root == null) return;

            // Dress and arm it once its model is on.
            if (v.Model != null && !_thirdDressed)
            {
                _thirdDressed = true;
                string held = _character.Held;
                if (!string.IsNullOrEmpty(held)) _views.OnEquipped(ThirdId, held);
                if (Arg("-rigWorn") is string worn)
                    foreach (string pair in worn.Split(',', StringSplitOptions.RemoveEmptyEntries))
                        if (pair.Split('=') is { Length: 2 } kv) _views.RigDress(ThirdId, kv[0].Trim(), kv[1].Trim());
                if (Arg("-rigSkin") is string sk) _views.RigDress(ThirdId, "skin", sk);
                if (Arg("-rigSuit") is string su) _views.RigDress(ThirdId, "suit", su);
                GD.Print($"rig: third-person stand-in armed {held}, worn {Arg("-rigWorn") ?? "-"}");
            }

            // Where it stands: the predictor's body, or (a downed crawl) its own drag.
            float dt = (float)Clock.Dt;
            if (_stripLeft > 0 && !_stripSlow && now - _thirdBorn >= _stripFrom - 0.2)
            {
                _stripSlow = true;
                Clock.StepFrames(_stripStep / 2);
            }
            if (_stripLeft > 0 && now - _thirdBorn >= _stripFrom + _stripN * _stripStep)
            {
                _stripLeft--;
                GetViewport().GetTexture().GetImage().SavePng(Arg("-uiShot").Replace(".png", $"_{_stripN++:00}.png"));
                if (_stripLeft == 0) GetTree().Quit();
            }
            if (_thirdSpeedOverride >= 0f)
            {
                Vec3 up = _thirdPos.Normalized();
                Vec3 f = _thirdFwd.RejectFrom(up).Normalized();
                double a = Mathf.DegToRad(_thirdHeading);
                Vec3 way = f * Math.Cos(a) + Vec3.Cross(f, up) * Math.Sin(a);
                _thirdPos = _thirdPos + way * (_thirdSpeedOverride * dt);
                _thirdMove = Frame.ToGodot(way);
                _thirdFwd = f;
            }
            else
            {
                _thirdPos = _predictor.Smooth.Pos;
                Vec3 f = st.Facing;
                if (f.Length > 1e-6) _thirdFwd = f;
            }
            Vec3 stood = _thirdPos;
            float? rise = null;
            double hop = now - _thirdBorn - _thirdJump;
            if (_thirdJump >= 0f && hop >= 0 && hop % 2 < 2 * Rules.JumpSpeed / Rules.Gravity)
            {
                hop %= 2;
                rise = (float)(Rules.JumpSpeed - Rules.Gravity * hop);
                stood = _thirdPos + _thirdPos.Normalized() * (Rules.JumpSpeed * hop - Rules.Gravity * hop * hop / 2);
            }
            v.Anim?.Air(rise);
            if (_thirdReload >= 0f && now - _thirdBorn >= _thirdReload && v.Grip is { ReloadU: < 0f } grip) { grip.Reload(2); _thirdReload += 3; }
            if (_thirdSwap >= 0f && now - _thirdBorn >= _thirdSwap)
            {
                string was = v.EquippedItem;
                _views.OnEquipped(ThirdId, _thirdOther);
                (_thirdOther, _thirdSwap) = (was, _thirdSwap + 3);
            }
            if (v.Anim != null) (v.Anim.Pitch, v.Anim.Move) = (_thirdAim, st.Move);
            EntityViews.Place(v.Root, stood, _thirdFwd);
            Vector3 at = v.Root.GlobalPosition;
            // Speed: the drag's own, else the predictor's ground speed (the drawn
            // position's per-frame delta jitters with the smoothing's corrections).
            float sp = _thirdSpeedOverride >= 0f ? _thirdSpeedOverride : (float)HorizontalSpeed(st);
            _thirdJitter = _thirdHasLast && dt > 1e-5f ? at.DistanceTo(_thirdLast) / dt : 0f;
            _thirdSpeed = Mathf.Lerp(_thirdSpeed, sp, 0.25f);
            _thirdLast = at; _thirdHasLast = true;

            if (_thirdRevive >= 0 && _thirdDowned && now - _thirdBorn >= _thirdRevive) { _thirdDowned = false; GD.Print("rig: third-person stand-in revived"); }
            bool downed = _thirdDowned || _selfDowned;
            if (v.Anim != null)
            {
                if (_viewModel.Swings != _thirdSwings)
                {
                    _thirdSwings = _viewModel.Swings;
                    _views.OnAttack(ThirdId);
                }
                if (!_thirdFrozen) _views.DriveLocal(v, _thirdSpeed, false, downed, _thirdMove);
                if (_thirdFreeze >= 0 && !_thirdFrozen && now - _thirdBorn >= _thirdFreeze)
                {
                    _thirdFrozen = true;
                    foreach (AnimationPlayer ap in AssetRegistry.Descendants<AnimationPlayer>(v.Model)) { ap.Pause(); break; }
                    GD.Print($"rig: third-person stand-in frozen on {v.Anim.Current}");
                }
            }

            // Other players' bodies standing in the shot (an earlier rig run's guest) step aside.
            foreach (EntityView o2 in _views.All)
                if (o2 != v && o2.Type == EntityType.Player && o2.Root != null && o2.Root.GlobalPosition.DistanceTo(at) < 6f) o2.Root.Visible = false;

            // The orbit camera, about the body's chest in its own frame.
            if (_thirdCam == null)
            {
                _thirdCam = new Camera3D { Name = "ThirdOrbit", Fov = 50f, Near = 0.05f, Far = _camera.Far };
                AddChild(_thirdCam);
                _thirdCam.MakeCurrent();
            }
            Basis b = v.Root.GlobalBasis.Orthonormalized();
            Vector3 upG = b.Y, fwdG = b.Z;   // the model frame: +Z forward (Frame.OrientationBasis)
            Vector3 o = _third.Value;
            Vector3 dir = (-fwdG).Rotated(upG, Mathf.DegToRad(o.X));   // yaw 0 behind, 90 its right
            Vector3 side = dir.Cross(upG).Normalized();
            dir = dir.Rotated(side, Mathf.DegToRad(o.Y)).Normalized();
            Vector3 target = at + upG * (downed ? Mathf.Min(_thirdAt, 0.35f) : _thirdAt);
            _thirdCam.GlobalPosition = target + dir * o.Z;
            _thirdCam.LookAt(target, upG);
            if (_thirdLight == null)
            {
                _thirdLight = new OmniLight3D { Name = "ThirdLight", LightEnergy = 1.6f, OmniRange = 8f, ShadowEnabled = false };
                AddChild(_thirdLight);
            }
            _thirdLight.GlobalPosition = _thirdCam.GlobalPosition + upG * 0.8f + side * 0.6f;
            FootSlide(v, dt);
            if (now - _thirdLog > 1.0)
            {
                _thirdLog = now;
                GD.Print(FormattableString.Invariant($"rig: third {v.Anim?.Current} speed={_thirdSpeed:F2} drawn={_thirdJitter:F2} rate={v.Anim?.Rate:F2} slide={Planted():F2} gun={BarrelUp(v, upG):F1} downed={downed}"));
                _footSpeeds.Clear();
            }
        }

        /// <summary>Degrees the held weapon points above level (HandsLog.BarrelUp).</summary>
        private static float BarrelUp(EntityView v, Vector3 up) => v.Held != null && IsInstanceValid(v.Held) ? HandsLog.BarrelUp(v.Held, up) : 0f;

        private readonly Vector3?[] _footAt = new Vector3?[2];
        private readonly System.Collections.Generic.List<float> _footSpeeds = new();

        /// <summary>m/s a planted foot slides over the ground: the slower foot's speed in the stillest quarter of the last second (a jog leaves the ground in between).</summary>
        private float Planted()
        {
            _footSpeeds.Sort();
            int n = _footSpeeds.Count / 4;
            float sum = 0f;
            for (int i = 0; i < n; i++) sum += _footSpeeds[i];
            return n > 0 ? sum / n : 0f;
        }

        private void FootSlide(EntityView v, float dt)
        {
            if (v.Model == null || dt < 1e-4f) return;
            foreach (Skeleton3D sk in AssetRegistry.Descendants<Skeleton3D>(v.Model))
            {
                float slow = float.MaxValue;
                for (int i = 0; i < 2; i++)
                {
                    int b = BoneMirror.Find(sk, i == 0 ? "ball_l" : "ball_r");
                    if (b < 0) return;
                    Vector3 at = (sk.GlobalTransform * sk.GetBoneGlobalPose(b)).Origin;
                    slow = _footAt[i] is Vector3 was ? Mathf.Min(slow, at.DistanceTo(was) / dt) : float.MaxValue;
                    _footAt[i] = at;
                }
                if (slow < 50f) _footSpeeds.Add(slow);
                return;
            }
        }
    
        /// <summary>-selftest: the legs turn the way the body moves and the chest does not.</summary>
        private static void LegChecks(System.Action<string, bool> Check)
        {
            var model = new Node3D();
            var sk = new Skeleton3D();
            var player = new AnimationPlayer();
            model.AddChild(sk);
            model.AddChild(player);
            var turns = new System.Collections.Generic.Dictionary<string, Quaternion>();
            foreach ((string bone, string parent) in new[] { ("Root", ""), ("pelvis", "Root"), ("spine_01", "pelvis"), ("thigh_l", "pelvis"), ("thigh_r", "pelvis"),
                ("spine_02", "spine_01"), ("spine_03", "spine_02"), ("neck_01", "spine_03"), ("clavicle_l", "spine_03"), ("clavicle_r", "spine_03"),
                ("upperarm_l", "clavicle_l"), ("upperarm_r", "clavicle_r") })
            {
                int b = sk.AddBone(bone);
                if (parent != "") sk.SetBoneParent(b, sk.FindBone(parent));
                sk.SetBonePoseRotation(b, turns[bone] = Quaternion.FromEuler(new Vector3(.3f * b, -.7f, .2f * b)));
            }
            Quaternion Under(string b)
            {
                Quaternion q = Quaternion.Identity;
                for (int i = sk.FindBone(b); i >= 0; i = sk.GetBoneParent(i)) q = sk.GetBonePoseRotation(i) * q;
                return q;
            }
            Quaternion spine = Under("spine_01"), left = Under("thigh_l"), right = Under("thigh_r"), neck = Under("neck_01"), arm = Under("upperarm_r");
            BodyTurn legs = BodyTurn.For(model, player);
            bool back = legs != null && legs.Aim(Vector3.Right, 100f);
            legs?.Apply();
            var quarter = new Quaternion(Vector3.Down, Mathf.Pi / 2);
            Check("legs: moving to its right turns both legs 90 degrees that way, and the chest not at all", legs != null && !back
                && Under("spine_01").AngleTo(spine) < .002f && Under("thigh_l").AngleTo(quarter * left) < .002f && Under("thigh_r").AngleTo(quarter * right) < .002f);
            // From the clip's pose again, as the mixer leaves it: 60 degrees up with a gun, then without.
            void Reset() { foreach (var kv in turns) sk.SetBonePoseRotation(sk.FindBone(kv.Key), kv.Value); }
            Quaternion Up(float deg) => new Quaternion(Vector3.Right, Mathf.DegToRad(deg));
            Reset();
            legs?.Look(60f, true);
            legs?.Apply();
            Check("aim: 60 degrees up is 60 at the head, half in the back and half left to the gun, and none at the legs", legs != null
                && Under("neck_01").AngleTo(Up(60f) * neck) < .002f && Under("upperarm_r").AngleTo(Up(30f) * arm) < .002f
                && Mathf.IsEqualApprox((float)sk.GetMeta(BodyTurn.GunMeta), 30f + BodyTurn.HoldDroop) && Under("thigh_l").AngleTo(quarter * left) < .002f);
            Reset();
            legs?.Look(-60f, false);
            legs?.Apply();
            Check("aim: without a gun the head looks down 60 degrees and the arms go only with the back", legs != null
                && Under("neck_01").AngleTo(Up(-60f) * neck) < .002f && Under("upperarm_r").AngleTo(Up(-15f) * arm) < .002f && (float)sk.GetMeta(BodyTurn.GunMeta) == 0f);
            model.Free();
            Check("legs: a heading is measured off the way the model faces", Mathf.IsEqualApprox(BodyTurn.Heading(Basis.Identity, Vector3.Right), 90f)
                && BodyTurn.Heading(Basis.Identity, Vector3.Forward) == 0f && BodyTurn.Heading(Basis.Identity, Vector3.Zero) == 0f
                && Mathf.IsEqualApprox(BodyTurn.Heading(Basis.Identity, Vector3.Left * 3f), -90f));
            Check("legs: backwards plays the gait in reverse, with hysteresis at the side",
                BodyTurn.Split(180f, false) == (0f, true) && BodyTurn.Split(-135f, false) == (45f, true) && BodyTurn.Split(45f, false) == (45f, false)
                && BodyTurn.Split(90f, false) == (90f, false) && BodyTurn.Split(100f, true) == (-80f, true) && BodyTurn.Split(90f, true) == (90f, false));
        }

        /// <summary>-selftest: the downed clip choice and the crawl's rate.</summary>
        private static void ArmsChecks(System.Action<string, bool> Check)
        {
            Check("downed: still = downed_idle, moving = crawl, with hysteresis",
                CharacterAnim.DownedClip(0f, false) == "downed_idle" && CharacterAnim.DownedClip(0.8f, false) == "crawl"
                && CharacterAnim.DownedClip(0.1f, true) == "crawl" && CharacterAnim.DownedClip(0.1f, false) == "downed_idle"
                && CharacterAnim.DownedClip(0.05f, true) == "downed_idle");
            Check("downed: the crawl plays at speed / 0.8 m/s, clamped",
                Mathf.IsEqualApprox(CharacterAnim.CrawlRate(0.8f), 1f) && Mathf.IsEqualApprox(CharacterAnim.CrawlRate(0.4f), 0.5f)
                && CharacterAnim.CrawlRate(0f) == CharacterAnim.CrawlMinRate && CharacterAnim.CrawlRate(9f) == CharacterAnim.CrawlMaxRate);
            Check("downed: the crawl clip is timed to the server's crawl", Mathf.IsEqualApprox(CharacterAnim.CrawlClipSpeed, (float)Rules.CrawlSpeed));
            LegChecks(Check);
            Check("jump: a jump shows at once, a fall after 0.15 s, a kerb never",
                CharacterAnim.AirStart(0.02f, 4.4f) == "jump" && CharacterAnim.AirStart(0.1f, -1f) == null && CharacterAnim.AirStart(0.2f, -1f) == "fall"
                && CharacterAnim.OneShot("jump_armed_pistol") && CharacterAnim.OneShot("land") && !CharacterAnim.OneShot("fall"));
            Check("act: kind, ticks and what it is about; a short one is refused",
                ActEvent.TryParse(new byte[] { 1, 40, 0 }, out ActEvent reload) && reload.Kind == ActEvent.Reload && reload.Ticks == 40 && reload.Detail == ""
                && ActEvent.TryParse(new byte[] { 2, 0, 1, (byte)'a', (byte)'b' }, out ActEvent toss) && toss.Kind == ActEvent.Throw && toss.Ticks == 256 && toss.Detail == "ab"
                && !ActEvent.TryParse(new byte[] { 1, 0 }, out _));
            Check("downed: revive plays once, the downed loops loop", CharacterAnim.OneShot("revive") && !CharacterAnim.OneShot("crawl") && !CharacterAnim.OneShot("downed_idle"));
        }
    }
}
