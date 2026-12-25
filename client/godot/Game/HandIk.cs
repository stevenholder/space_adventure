// Phase 27: the hands on the weapon, by IK (ROADMAP "Phase 27").
//
// A first-person gun is posed by code under the camera (ViewModel.Tick); the
// fp_* clips keep playing underneath for the spine, shoulders, fingers and the
// elbow's swing, and this modifier owns the arm chains: every frame, after
// the AnimationPlayer and before the skin and the bone attachments see the
// pose, each hand bone is put where its hold empty sits on the weapon's
// socket (`grip` / `fore`): `hold.<rifle|pistol>.<r|l>`, made per body by
// art/tools/bpy/human.py's contact grip, position AND turn. A body without
// them falls back to its palm mount (`hand.r` / `hand.l`) on the socket,
// turned as the hold clip turns the hand relative to the gun. Two bones,
// solved analytically; the clip's own elbow is the pole, so the elbow swings
// the way the clip swings it.
//
// Task 4: the "weapon" is whatever ViewModel poses -- a gun, a blade (the
// `hold.melee*` empties on `grip` / `fore`), or for empty hands an invisible
// node whose `grip` / `fore` children are the fists' camera-space targets.
// A reload moves the left hand off `fore` by `Grab`: a frame in the weapon's
// space that stands in for the socket, so the hand stays on IK (weight 1)
// the whole way and follows the curve instead of fading to a clip.

using System;
using System.Collections.Generic;
using Godot;

namespace SpaceAdventure.Game
{
    public sealed partial class HandIk : SkeletonModifier3D
    {
        /// <summary>One arm: its three bones, the hand's turn relative to the weapon and its mount in hand-bone space.</summary>
        private struct Arm
        {
            public int Up, Low, Hand;
            public Basis Rel;            // hand bone basis = weapon basis * Rel (skeleton space)
            public Vector3 Mount;        // the mount's origin in hand-bone space
            public Node3D MountNode;     // that mount (a hold empty, or the palm mount)
            public bool Held;            // MountNode is a hold empty: its frame goes ON the socket
            public Node3D Socket;        // on the weapon
            public Basis S;              // the socket's turn in the weapon's frame
            public int[] Fingers;        // every bone under the hand (fingers, thumb)...
            public Quaternion[] Grip;    // ...and its local rotation in the hold clip at t = 0
            public bool Ok;
        }

        private readonly Arm[] _arms = new Arm[2];   // 0 right, 1 left

        /// <summary>
        /// The last solve, skeleton space, by bone: Skeleton3D hands the clip's
        /// pose back after its modifiers, so this is the only place the arms
        /// as drawn can be read (ViewModel.FpAudit).
        /// </summary>
        public readonly Dictionary<int, Transform3D> Solved = new Dictionary<int, Transform3D>();

        /// <summary>
        /// Last solve: how far (m) the worse hand on the gun was beyond its
        /// arm's reach (negative: slack). ViewModel pulls the gun in by it,
        /// so a body with short arms or shoulders set back still holds it.
        /// </summary>
        public float Short { get; private set; }

        /// <summary>The weapon whose frame (bore +Z, top +Y) the hands hold; posed before the skeleton updates.</summary>
        public Node3D Weapon;

        /// <summary>Per hand, 0 = the clip's arm, 1 = on the socket. ViewModel eases them.</summary>
        public float WeightR = 1f, WeightL = 1f;

        /// <summary>
        /// Per hand (0 right, 1 left), a frame in the WEAPON's own space that
        /// stands in for its socket: a reload's travelling hand (ViewModel's
        /// target curve). Null: the socket itself.
        /// </summary>
        public readonly Transform3D?[] Grab = new Transform3D?[2];

        /// <summary>
        /// Per hand, a world point the elbow bends toward instead of the
        /// clip's elbow (a blade's guard: the elbow out to the side, so the
        /// forearm runs across under the blade). Null: the clip's elbow.
        /// </summary>
        public readonly Vector3?[] Pole = new Vector3?[2];

        /// <summary>
        /// Framing pass (2026-12-19): where no Pole is set, how far (0..1) each
        /// elbow is sent from the clip's elbow toward the point straight back
        /// down the hand's knuckle line (wrist -> middle knuckle) -- the
        /// elbow that leaves the wrist straight. 0: the clip's elbow.
        /// </summary>
        public float Straight;
        /// <summary>World point -> inside the camera's view (ViewModel sets it): Straight's elbows avoid such points.</summary>
        public System.Func<Vector3, bool> InView;
        /// <summary>Whether Straight's elbows are kept StraightDrop under the wrist (guns: yes; a blade's swing carries the hand below the elbow).</summary>
        public bool KeepUnder = true;
        public const float StraightDrop = 0.06f;   // m: the elbow is kept at least this far under the wrist (GDD: never above the hand)
        /// <summary>
        /// Third person, a gun: how far out the firing elbow is wanted, degrees
        /// round the shoulder-wrist line from straight down (0) to straight out
        /// (90). Straight down asks least of the wrist, but it lays the forearm
        /// on the chest, and on armor through it. "Elbow pointing out, but not
        /// exaggerated"; the hand, the grip and the gun do not move.
        /// </summary>
        public const float FlareOut = 40f;
        private const float FlareCost = 1.2f;       // cost per degree off FlareOut, against one degree of wrist bend
        private const int ElbowTries = 36;          // every 10 deg round the shoulder-wrist line
        private const float ElbowFromClip = 0.03f;  // cost per degree away from the clip's elbow, against one degree of wrist bend

        // ---- pose anatomy pass (2026-12-19) ---------------------------------
        // A wrist is not one angle. The hand turns against the forearm three
        // ways, each with its own range (human limits, the GDD's "pose
        // anatomy"): forearm ROLL about its own axis (pronation/supination,
        // 0 = thumb up, palm toward the body's midline, + = palm up), wrist
        // FLEX (+ toward the palm, - extension) and DEVIATION (+ toward the
        // thumb / radial, - toward the little finger / ulnar). Flex and
        // deviation are the knuckle line (wrist -> middle knuckle: the third
        // metacarpal) against the forearm, 0 when in line -- NOT from the rest
        // hand: the UBC bodies' rest hand is modelled 18 degrees radial and 9
        // flexed (HandOf keeps those numbers for the log). Roll is from the
        // elbow's hinge, the palm by its knuckle row (MakeHuman's hand bone
        // +Z is ~40 degrees off it). human.py arm_numbers() measures the same way.
        public const float RollMax = 70f, RollHard = 85f, FlexMax = 40f, UlnarMax = 30f, RadialMax = 15f;

        /// <summary>(flex, deviation, roll), degrees, of a hand whose knuckle line is `k` and knuckle row (index - pinky) `row`, on a forearm elbow `e` -> wrist `w` from shoulder `s`. No rest offset.</summary>
        public static (float flex, float dev, float roll) Measure(Vector3 s, Vector3 e, Vector3 w, Vector3 k, Vector3 row, bool right)
        {
            Vector3 f = (w - e).Normalized(), u = (e - s).Normalized();
            k = k.Normalized();
            Vector3 c = k.Cross(row).Normalized(), n = right ? -c : c;
            Vector3 r = n.Cross(k).Normalized();
            if (r.Dot(row) < 0f) r = -r;
            float flex = Mathf.RadToDeg(Mathf.Atan2(-f.Dot(n), f.Dot(k)));
            float dev = Mathf.RadToDeg(Mathf.Atan2(-f.Dot(r), f.Dot(k)));
            Vector3 m = right ? f.Cross(u) : u.Cross(f);
            m -= f * m.Dot(f);
            Vector3 aw = -(u - f * u.Dot(f)), nn = n - f * n.Dot(f);
            if (m.LengthSquared() < 1e-8f || aw.LengthSquared() < 1e-8f || nn.LengthSquared() < 1e-8f) return (flex, dev, 0f);
            m = m.Normalized(); aw = aw.Normalized(); nn = nn.Normalized();
            return (flex, dev, Mathf.RadToDeg(Mathf.Atan2(nn.Dot(aw), nn.Dot(m))));
        }

        /// <summary>How far a (rest-relative) wrist and roll are past the comfortable: degrees over each limit, weighted, plus a small pull toward neutral.</summary>
        public static float AnatCost(float flex, float dev, float roll)
        {
            float over = Mathf.Max(0f, Mathf.Abs(flex) - FlexMax) + Mathf.Max(0f, -dev - UlnarMax) + Mathf.Max(0f, dev - RadialMax) + Mathf.Max(0f, Mathf.Abs(roll) - RollMax);
            return 6f * over + 0.5f * Mathf.Abs(flex) + 0.6f * Mathf.Abs(dev) + 0.4f * Mathf.Abs(roll);
        }

        private readonly Dictionary<int, (int mid, int idx, int pnk, float flex0, float dev0)> _hand = new Dictionary<int, (int, int, int, float, float)>();
        /// <summary>A hand's knuckle bones and its rest neutral (flex, deviation against its own forearm at rest).</summary>
        private (int mid, int idx, int pnk, float flex0, float dev0) HandOf(Skeleton3D sk, int hand)
        {
            if (_hand.TryGetValue(hand, out var got)) return got;
            int mid = -1, idx = -1, pnk = -1;
            for (int b = 0; b < sk.GetBoneCount(); b++)
            {
                if (sk.GetBoneParent(b) != hand) continue;
                string n = sk.GetBoneName(b);
                if (n.StartsWith("middle_01")) mid = b; else if (n.StartsWith("index_01")) idx = b; else if (n.StartsWith("pinky_01")) pnk = b;
            }
            float f0 = 0f, d0 = 0f;
            int low = sk.GetBoneParent(hand), up = low >= 0 ? sk.GetBoneParent(low) : -1;
            if (mid >= 0 && idx >= 0 && pnk >= 0 && up >= 0)
            {
                Transform3D h = sk.GetBoneGlobalRest(hand);
                bool right = sk.GetBoneName(hand).Contains("_r");
                (f0, d0, _) = Measure(sk.GetBoneGlobalRest(up).Origin, sk.GetBoneGlobalRest(low).Origin, h.Origin,
                    h.Basis * sk.GetBoneRest(mid).Origin, h.Basis * (sk.GetBoneRest(idx).Origin - sk.GetBoneRest(pnk).Origin), right);
            }
            return _hand[hand] = (mid, idx, pnk, f0, d0);
        }

        /// <summary>The last solve's (flex, deviation, roll) on side 0 right / 1 left (see Measure); null unknown.</summary>
        public (float flex, float dev, float roll)? Anatomy(int side)
        {
            Skeleton3D sk = GetSkeleton();
            Arm a = _arms[side];
            if (sk == null || !a.Ok || !Solved.TryGetValue(a.Hand, out Transform3D h) || !Solved.TryGetValue(a.Low, out Transform3D l) || !Solved.TryGetValue(a.Up, out Transform3D up)) return null;
            var hd = HandOf(sk, a.Hand);
            if (hd.mid < 0 || hd.idx < 0 || hd.pnk < 0) return null;
            var (fl, dv, rl) = Measure(up.Origin, l.Origin, h.Origin, h.Basis * sk.GetBoneRest(hd.mid).Origin, h.Basis * (sk.GetBoneRest(hd.idx).Origin - sk.GetBoneRest(hd.pnk).Origin), side == 0);
            return (fl, dv, rl);
        }

        /// <summary>`Anatomy` as text: flex/dev/roll per side, `-` unknown.</summary>
        public string AnatomyText()
        {
            string One(int s) => Anatomy(s) is var (f, d, r) ? FormattableString.Invariant($"{f:F0}/{d:F0}/{r:F0}") : "-";
            return $"{One(0)},{One(1)}";
        }

        /// <summary>
        /// Of every elbow the two bones allow for a wrist at `target` (a
        /// circle round the shoulder-wrist line), the one that asks least of
        /// the wrist AND the forearm's roll (AnatCost; the straightest wrist
        /// alone could leave the forearm twisted past what it turns), kept
        /// StraightDrop under the wrist, and a little drawn to the clip's
        /// elbow so a tie keeps the clip's side. Skeleton space. `hb` is the
        /// hand's turn.
        /// </summary>
        private Vector3 BestElbow(Skeleton3D sk, Arm a, Vector3 target, Basis hb, bool right, Vector3 clipElbow, System.Func<Vector3, bool> inView) =>
            BestElbow(sk, a, target, hb, right, clipElbow, inView, out _);

        /// <summary>
        /// Pose anatomy pass: what holding the weapon at `weaponWorld` would
        /// ask of arm `side` -- the least AnatCost round its elbow circle (the
        /// same search the solve makes), the hand on its socket or on `grab`
        /// (weapon frame). ViewModel spins a blade about its own axis by it.
        /// </summary>
        public float ArmCost(int side, Transform3D weaponWorld, Transform3D? grab = null)
        {
            Skeleton3D sk = GetSkeleton();
            Arm a = _arms[side];
            if (sk == null || !a.Ok || Weapon == null || !IsInstanceValid(a.Socket) || !IsInstanceValid(Weapon)) return 0f;
            Transform3D skInv = sk.GlobalTransform.AffineInverse();
            Basis w = sk.GlobalBasis.Orthonormalized().Inverse() * weaponWorld.Basis.Orthonormalized();
            Basis hb = (grab is Transform3D g ? w * g.Basis.Orthonormalized() * a.S.Inverse() * a.Rel : w * a.Rel).Orthonormalized();
            Vector3 local = grab is Transform3D g2 ? g2.Origin : Weapon.GlobalTransform.AffineInverse() * a.Socket.GlobalPosition;
            Vector3 target = skInv * (weaponWorld * local) - hb * a.Mount;
            Vector3? sh = ShoulderAt[side] is Vector3 sw ? skInv * sw : null;
            BestElbow(sk, a, target, hb, side == 0, sk.GetBoneGlobalPose(a.Low).Origin, InView, out float cost, sh);
            return cost;
        }

        // ---- arms pass 3 (2026-12-20): the first-person shoulders are free --
        // Shipped shooters do not hang first-person arms off a torso at the
        // camera: the viewmodel's shoulders go wherever the hands and the
        // forearms look right (the torso is never seen). ViewModel authors a
        // shoulder point per hold and state (camera space, eased like the
        // other pose weights) and sets it here as a world point each frame;
        // the clavicle is translated so the upper arm's root lands on it,
        // the arm then solved from there. Null: the clip's shoulder.
        public readonly Vector3?[] ShoulderAt = new Vector3?[2];

        /// <summary>Translate arm `a`'s clavicle so its upper arm's root sits at `want` (skeleton space).</summary>
        private static void MoveShoulder(Skeleton3D sk, Arm a, Vector3 want)
        {
            int cl = sk.GetBoneParent(a.Up);
            if (cl < 0) return;
            Vector3 d = want - sk.GetBoneGlobalPose(a.Up).Origin;
            if (d.LengthSquared() < 1e-12f) return;
            int pp = sk.GetBoneParent(cl);
            Basis pb = pp >= 0 ? sk.GetBoneGlobalPose(pp).Basis : Basis.Identity;
            sk.SetBonePosePosition(cl, sk.GetBonePosePosition(cl) + pb.Inverse() * d);
        }

        private readonly Vector3[] _lastTarget = new Vector3[2];
        private readonly Basis[] _lastHb = new Basis[2];

        /// <summary>
        /// Tuning probe (arms pass 3): searches wrist flex, deviation, the
        /// upper arm's turn about the forearm and the elbow's bend for the
        /// shoulder (world) with the least AnatCost plus `place` (a world
        /// point's cost: out of the view, low, clear of the eye). Returns it,
        /// with the (flex, dev, roll) it gives.
        /// </summary>
        public (Vector3 at, float flex, float dev, float roll)? BestShoulder(int side, System.Func<Vector3, Vector3, float> place, float flexPref = 0f, float devPref = 0f)
        {
            Skeleton3D sk = GetSkeleton();
            if (sk == null || !_arms[side].Ok || !_hasTarget[side]) return null;
            Transform3D g = sk.GlobalTransform;
            var r = ShoulderSearch(sk, side, _lastTarget[side], _lastHb[side], (a, b) => place(g * a, g * b), flexPref, devPref, 5f, 4f, 10, 20f);
            return r is var (at, f, d, rl, _) ? (g * at, f, d, rl) : null;
        }

        /// <summary>
        /// The search under BestShoulder and the curves' automatic shoulder:
        /// wrist flex (-35..35), deviation (-28..12), the upper arm's turn
        /// about the forearm and the elbow's bend (70..150), skeleton space;
        /// `place` costs a (shoulder, elbow) pair, skeleton space.
        /// </summary>
        private (Vector3 at, float flex, float dev, float roll, Vector3 elbow)? ShoulderSearch(Skeleton3D sk, int side, Vector3 w, Basis hb, System.Func<Vector3, Vector3, float> place,
            float flexPref, float devPref, float fStep, float dStep, int turnStep, float bendStep)
        {
            Arm a = _arms[side];
            var hd = HandOf(sk, a.Hand);
            if (hd.mid < 0 || hd.idx < 0 || hd.pnk < 0) return null;
            bool right = side == 0;
            Vector3 k = (hb * sk.GetBoneRest(hd.mid).Origin).Normalized();
            Vector3 row = hb * (sk.GetBoneRest(hd.idx).Origin - sk.GetBoneRest(hd.pnk).Origin);
            Vector3 c = k.Cross(row).Normalized(), n = right ? -c : c, r = n.Cross(k).Normalized();
            if (r.Dot(row) < 0f) r = -r;
            float la = sk.GetBoneRest(a.Low).Origin.Length(), lb = sk.GetBoneRest(a.Hand).Origin.Length();
            float best = float.PositiveInfinity; (Vector3, float, float, float, Vector3)? got = null;
            for (float fl = -35f; fl <= 35.1f; fl += fStep)
                for (float dv = -28f; dv <= 12.1f; dv += dStep)
                {
                    Vector3 f = (k - Mathf.Tan(Mathf.DegToRad(fl)) * n - Mathf.Tan(Mathf.DegToRad(dv)) * r).Normalized();
                    Vector3 p = (Mathf.Abs(f.Y) < 0.9f ? Vector3.Up : Vector3.Right).Cross(f).Normalized(), q = f.Cross(p);
                    Vector3 e = w - f * lb;
                    for (int i = 0; i < 360; i += turnStep)
                        for (float bend = 70f; bend <= 150.1f; bend += bendStep)
                        {
                            float th = Mathf.DegToRad(i), ang = Mathf.Pi - Mathf.DegToRad(bend);
                            Vector3 aw = p * Mathf.Cos(th) + q * Mathf.Sin(th);
                            Vector3 s = e - (f * Mathf.Cos(ang) - aw * Mathf.Sin(ang)) * la;
                            var (_, _, rl) = Measure(s, e, w, k, row, right);
                            float cost = AnatCost(fl, dv, rl) - 0.5f * Mathf.Abs(fl) - 0.6f * Mathf.Abs(dv) + 0.5f * Mathf.Abs(fl - flexPref) + 0.6f * Mathf.Abs(dv - devPref) + place(s, e);
                            if (cost < best) { best = cost; got = (s, fl, dv, rl, e); }
                        }
                }
            return got;
        }

        // ---- the curves' shoulders (arms pass 3) ----------------------------
        // A reload and a swing move a hand through turns no single shoulder
        // serves (the magazine, the cut). While one runs, ViewModel raises
        // AutoW and each shoulder follows the search above (a coarse grid,
        // ~2k tries a side, every frame), drawn toward where it was last
        // frame and eased (AutoRate per second), blended over the authored
        // ShoulderAt by AutoW. Place: ViewModel's cost of a world (shoulder,
        // elbow) -- out of the view, below the eye, clear of the lens.
        public readonly float[] AutoW = new float[2];
        public System.Func<int, Vector3, Vector3, float> Place;
        public bool AutoPole;                       // the search's elbow becomes the pole too
        public float AutoFlexR, AutoDevR;           // the firing hand's preferred wrist on a gun (power grip)
        private const float AutoRate = 18f, AutoStay = 40f;   // ease 1/s; cost per metre from last frame's shoulder
        private readonly Vector3?[] _auto = new Vector3?[2];   // skeleton space
        private readonly Vector3?[] _autoE = new Vector3?[2];   // its elbow, skeleton space (the pole)
        private readonly Vector3?[] _autoWorld = new Vector3?[2];   // the shoulder used, world (a worn piece's skeleton repeats it)

        /// <summary>
        /// Tuning probe (arms pass 3): for side's last solve (its wrist target
        /// and hand turn), the shoulder (world) that gives the wrist exactly
        /// `flex`/`dev` with the elbow at `bend` degrees (interior) and the
        /// forearm's roll as near `roll` as the upper arm allows.
        /// </summary>
        public Vector3? IdealShoulder(int side, float flex, float dev, float roll, float bend)
        {
            Skeleton3D sk = GetSkeleton();
            Arm a = _arms[side];
            if (sk == null || !a.Ok || !_hasTarget[side]) return null;
            var hd = HandOf(sk, a.Hand);
            if (hd.mid < 0 || hd.idx < 0 || hd.pnk < 0) return null;
            Basis hb = _lastHb[side];
            Vector3 w = _lastTarget[side];
            bool right = side == 0;
            Vector3 k = (hb * sk.GetBoneRest(hd.mid).Origin).Normalized();
            Vector3 row = hb * (sk.GetBoneRest(hd.idx).Origin - sk.GetBoneRest(hd.pnk).Origin);
            Vector3 c = k.Cross(row).Normalized(), n = right ? -c : c, r = n.Cross(k).Normalized();
            if (r.Dot(row) < 0f) r = -r;
            Vector3 f = (k - Mathf.Tan(Mathf.DegToRad(flex)) * n - Mathf.Tan(Mathf.DegToRad(dev)) * r).Normalized();
            float la = sk.GetBoneRest(a.Low).Origin.Length(), lb = sk.GetBoneRest(a.Hand).Origin.Length();
            Vector3 p = (Mathf.Abs(f.Y) < 0.9f ? Vector3.Up : Vector3.Right).Cross(f).Normalized(), q = f.Cross(p);
            float best = float.PositiveInfinity; Vector3 at = w;
            float ang = Mathf.Pi - Mathf.DegToRad(bend);
            for (int i = 0; i < 360; i += 2)
            {
                float th = Mathf.DegToRad(i);
                Vector3 aw = p * Mathf.Cos(th) + q * Mathf.Sin(th);
                Vector3 u = f * Mathf.Cos(ang) - aw * Mathf.Sin(ang);
                Vector3 e = w - f * lb, s = e - u * la;
                var (_, _, rl) = Measure(s, e, w, k, row, right);
                float cost = Mathf.Abs(rl - roll);
                if (cost < best) { best = cost; at = s; }
            }
            return sk.GlobalTransform * at;
        }

        private Vector3 BestElbow(Skeleton3D sk, Arm a, Vector3 target, Basis hb, bool right, Vector3 clipElbow, System.Func<Vector3, bool> inView, out float bestCostOut, Vector3? shoulder = null)
        {
            bestCostOut = 0f;
            var hd = HandOf(sk, a.Hand);
            Vector3 k = hb * sk.GetBoneRest(hd.mid).Origin;
            Vector3 row = hd.idx >= 0 && hd.pnk >= 0 ? hb * (sk.GetBoneRest(hd.idx).Origin - sk.GetBoneRest(hd.pnk).Origin) : Vector3.Zero;
            Vector3 s0 = sk.GetBoneGlobalPose(a.Up).Origin, e = sk.GetBoneGlobalPose(a.Low).Origin, h = sk.GetBoneGlobalPose(a.Hand).Origin;
            float la = (e - s0).Length(), lb = (h - e).Length();
            // Arms pass 3: a moved shoulder (ShoulderAt) carries the clip's elbow with it.
            Vector3 s = shoulder ?? s0;
            clipElbow += s - s0;
            Vector3 st = target - s;
            float d = Mathf.Clamp(st.Length(), Mathf.Abs(la - lb) + 1e-4f, la + lb - 1e-4f);
            if (la < 1e-5f || lb < 1e-5f || st.LengthSquared() < 1e-10f) return clipElbow;
            Vector3 dir = st.Normalized(), t = s + dir * d;
            float x = (la * la - lb * lb + d * d) / (2f * d), r = Mathf.Sqrt(Mathf.Max(la * la - x * x, 0f));
            Vector3 c = s + dir * x;
            Vector3 u = (Mathf.Abs(dir.Y) < 0.9f ? Vector3.Up : Vector3.Right).Cross(dir).Normalized(), v = dir.Cross(u);
            Vector3 toClip = clipElbow - c; toClip -= dir * toClip.Dot(dir);
            float sc = Mathf.Max(sk.GlobalBasis.Scale.X, 1e-4f);
            // The firing elbow's flare: from straight down toward the arm's own side.
            Vector3 down = (Vector3.Down - dir * Vector3.Down.Dot(dir)).Normalized();
            Vector3 side = dir.Cross(down);
            if (side.X * sk.GetBoneGlobalRest(a.Up).Origin.X < 0f) side = -side;
            bool flare = right && _gun && inView == null && Mathf.Abs(dir.Y) < 0.9f;
            Vector3 best = clipElbow; float bestCost = float.PositiveInfinity;
            for (int i = 0; i < ElbowTries; i++)
            {
                float th = Mathf.Tau * i / ElbowTries;
                Vector3 off = u * Mathf.Cos(th) + v * Mathf.Sin(th), el = c + off * r;
                float cost;
                if (row.LengthSquared() > 1e-10f)
                {
                    var (fl, dv, rl) = Measure(s, el, t, k, row, right);
                    cost = AnatCost(fl, dv, rl);
                }
                else cost = Mathf.RadToDeg((t - el).AngleTo(k));
                if (flare) cost += FlareCost * Mathf.Abs(FlareOut - Mathf.RadToDeg(Mathf.Atan2(off.Dot(side), off.Dot(down))));
                if (toClip.LengthSquared() > 1e-10f) cost += ElbowFromClip * Mathf.RadToDeg(off.AngleTo(toClip));
                if (KeepUnder && el.Y > t.Y - StraightDrop / sc) cost += 1000f + (el.Y - t.Y) * sc * 1000f;
                // An elbow in the view is an upper arm ending in the frame (GDD "First-person arms").
                if (inView != null && inView(sk.GlobalTransform * el)) cost += 200f;
                if (cost < bestCost) { bestCost = cost; best = el; }
            }
            bestCostOut = bestCost;
            return best;
        }

        /// <summary>Last solve: where each hand's mount was sent, world space (the socket, or its Grab); null before a solve.</summary>
        public Vector3? TargetOf(int side) => _arms[side].Ok && _hasTarget[side] ? _target[side] : null;
        private readonly Vector3[] _target = new Vector3[2];
        private readonly bool[] _hasTarget = new bool[2];

        /// <summary>The node each hand puts on its socket (0 right, 1 left): a hold empty, else the palm mount; null when unset.</summary>
        public Node3D MountOf(int side) => _arms[side].Ok ? _arms[side].MountNode : null;

        /// <summary>Whether the hands go by the body's hold empties (else the palm mounts and the clip's turn).</summary>
        public bool Held => _arms[0].Held || _arms[1].Held;

        /// <summary>
        /// The last solve's wrist bend (degrees) on side 0 right / 1 left:
        /// forearm (elbow -> wrist) against the knuckles (wrist -> middle
        /// finger's base), as human.py audit_fp measures it. -1 unknown.
        /// </summary>
        public float WristBend(int side)
        {
            Skeleton3D sk = GetSkeleton();
            Arm a = _arms[side];
            if (sk == null || !a.Ok || !Solved.TryGetValue(a.Hand, out Transform3D h) || !Solved.TryGetValue(a.Low, out Transform3D l)) return -1f;
            // By parent and prefix: an imported skeleton may carry suffixed names (`_2`).
            int mid = -1;
            for (int b = 0; b < sk.GetBoneCount() && mid < 0; b++)
                if (sk.GetBoneParent(b) == a.Hand && sk.GetBoneName(b).StartsWith("middle_01")) mid = b;
            if (mid < 0) return -1f;
            Vector3 knuckle = h * sk.GetBoneRest(mid).Origin - h.Origin;
            return Mathf.RadToDeg((h.Origin - l.Origin).AngleTo(knuckle));
        }

        /// <summary>
        /// The hand's knuckle line (wrist -> middle finger's base) in the
        /// WEAPON's own frame as the hold has it: what a blade is rolled by so
        /// the knuckles run on along the forearm (ViewModel). Null when unknown.
        /// </summary>
        public Vector3? KnuckleOf(int side)
        {
            Skeleton3D sk = GetParent() as Skeleton3D;
            Arm a = _arms[side];
            if (sk == null || !a.Ok) return null;
            for (int b = 0; b < sk.GetBoneCount(); b++)
                if (sk.GetBoneParent(b) == a.Hand && sk.GetBoneName(b).StartsWith("middle_01"))
                    return (a.Rel * sk.GetBoneRest(b).Origin).Normalized();
            return null;
        }

        /// <summary>The way the hand's palm faces in the WEAPON's own frame as the hold has it (Measure's palm normal). Null when unknown.</summary>
        public Vector3? PalmOf(int side)
        {
            Skeleton3D sk = GetParent() as Skeleton3D;
            Arm a = _arms[side];
            if (sk == null || !a.Ok) return null;
            var hd = HandOf(sk, a.Hand);
            if (hd.mid < 0 || hd.idx < 0 || hd.pnk < 0) return null;
            Vector3 c = (a.Rel * sk.GetBoneRest(hd.mid).Origin).Cross(a.Rel * (sk.GetBoneRest(hd.idx).Origin - sk.GetBoneRest(hd.pnk).Origin));
            return (side == 0 ? -c : c).Normalized();
        }

        /// <summary>A worn piece's skeleton: repeat its wearer's solve (same bones, same clip pose by BoneMirror).</summary>
        public HandIk Source;

        /// <summary>
        /// Records, once per (body, weapon class), each hand's turn relative
        /// to the weapon. With the body's `hold.<hold>.<side>` empties that
        /// turn is exact: the empty's frame on the socket's. Without them
        /// it is the hand's turn in the hold clip `clip` at t = 0, where the weapon's
        /// bore runs down the body's forward and its top up the body's up --
        /// i.e. the weapon frame is the body model's own (`body`, the holder
        /// Attach returns: +Z forward after its flip, as a weapon holder's
        /// +Z is its bore). Mounts are found by name under their bone
        /// attachments; false when the body lacks either.
        /// </summary>
        public bool Reference(Node3D body, Animation clip, Node3D weapon, string hold = null)
        {
            Skeleton3D sk = GetParent() as Skeleton3D;
            Weapon = weapon;
            _arms[0].Ok = _arms[1].Ok = false;
            _hasTarget[0] = _hasTarget[1] = false;
            _gun = hold == "rifle" || hold == "pistol";
            if (sk == null || clip == null || weapon == null) return false;
            // The weapon's reference frame (the body's) in skeleton space.
            Basis wRef = sk.GlobalBasis.Orthonormalized().Inverse() * body.GlobalBasis.Orthonormalized();
            var pose = new Dictionary<int, Transform3D>();
            for (int s = 0; s < 2; s++)
            {
                Node3D mount = hold != null ? AssetRegistry.FindNode(body, $"hold.{hold}.{(s == 0 ? "r" : "l")}") : null;
                bool held = mount != null;
                mount ??= AssetRegistry.FindNode(body, s == 0 ? "hand.r" : "hand.l");
                Node3D socket = AssetRegistry.FindNode(weapon, s == 0 ? "grip" : "fore");
                BoneAttachment3D att = null;
                for (Node n = mount; n != null && n != sk; n = n.GetParent())
                    if (n is BoneAttachment3D a) { att = a; break; }
                if (att == null || socket == null) continue;
                int hand = att.BoneIdx, low = hand >= 0 ? sk.GetBoneParent(hand) : -1, up = low >= 0 ? sk.GetBoneParent(low) : -1;
                if (up < 0) continue;
                Basis href = RefGlobal(sk, clip, hand, pose).Basis.Orthonormalized();
                // The fingers keep the hold clip's grip whatever clip plays
                // (hip, aimed, walking, firing all closed the same way).
                var fingers = new List<int>();
                for (int b = 0; b < sk.GetBoneCount(); b++)
                    for (int p = sk.GetBoneParent(b); p >= 0; p = sk.GetBoneParent(p))
                        if (p == hand) { fingers.Add(b); break; }
                var grip = new Quaternion[fingers.Count];
                for (int i = 0; i < grip.Length; i++)
                    grip[i] = RefLocal(sk, clip, fingers[i]).Basis.Orthonormalized().GetRotationQuaternion().Normalized();
                // Held: hand * (empty in hand) = weapon * (socket in weapon), so
                // hand = weapon * S * E^-1, whatever pose the bones are in now.
                Basis S = weapon.GlobalBasis.Orthonormalized().Inverse() * socket.GlobalBasis.Orthonormalized();
                Basis E = att.GlobalBasis.Orthonormalized().Inverse() * mount.GlobalBasis.Orthonormalized();
                _arms[s] = new Arm
                {
                    Up = up, Low = low, Hand = hand, Socket = socket, S = S.Orthonormalized(), Ok = true, MountNode = mount, Held = held,
                    Fingers = fingers.ToArray(), Grip = grip,
                    Rel = (held ? S * E.Inverse() : wRef.Inverse() * href).Orthonormalized(),
                    // A rigid chain under the attachment: valid whatever the pose.
                    Mount = (att.GlobalTransform.AffineInverse() * mount.GlobalTransform).Origin,
                };
            }
            return _arms[0].Ok || _arms[1].Ok;
        }

        /// <summary>
        /// After Reference, and after Grab is set: lays a hand's thumb along
        /// another way than the clip does. Both are directions in the weapon's own space.
        /// </summary>
        public void LayThumb(int side, Vector3 from, Vector3 to)
        {
            Arm a = _arms[side];
            if (!a.Ok || GetParent() is not Skeleton3D sk) return;
            Basis hand = ((Grab[side]?.Basis ?? a.S) * a.S.Inverse() * a.Rel).Orthonormalized();
            var turn = new Basis(new Quaternion(from.Normalized(), to.Normalized()));
            for (int i = 0; i < a.Fingers.Length; i++)
                if (sk.GetBoneName(a.Fingers[i]).ToString().StartsWith("thumb_01"))
                    a.Grip[i] = (hand.Inverse() * turn * hand * new Basis(a.Grip[i])).Orthonormalized().GetRotationQuaternion();
        }

        /// <summary>A bone's skeleton-space pose in `clip` at t = 0 (rest where a bone has no track).</summary>
        private static Transform3D RefGlobal(Skeleton3D sk, Animation clip, int bone, Dictionary<int, Transform3D> memo)
        {
            if (memo.TryGetValue(bone, out Transform3D got)) return got;
            Transform3D local = RefLocal(sk, clip, bone);
            int parent = sk.GetBoneParent(bone);
            Transform3D g = parent >= 0 ? RefGlobal(sk, clip, parent, memo) * local : local;
            memo[bone] = g;
            return g;
        }

        /// <summary>A bone's local pose in `clip` at t = 0 (rest where it has no track).</summary>
        private static Transform3D RefLocal(Skeleton3D sk, Animation clip, int bone)
        {
            Transform3D rest = sk.GetBoneRest(bone);
            Vector3 pos = rest.Origin, scl = rest.Basis.Scale;
            Quaternion rot = rest.Basis.Orthonormalized().GetRotationQuaternion();
            string name = sk.GetBoneName(bone);
            for (int t = 0; t < clip.GetTrackCount(); t++)
            {
                if (clip.TrackGetPath(t).GetConcatenatedSubNames() != name) continue;
                switch (clip.TrackGetType(t))
                {
                    case Animation.TrackType.Position3D: pos = clip.PositionTrackInterpolate(t, 0); break;
                    case Animation.TrackType.Rotation3D: rot = clip.RotationTrackInterpolate(t, 0); break;
                    case Animation.TrackType.Scale3D: scl = clip.ScaleTrackInterpolate(t, 0); break;
                }
            }
            return new Transform3D(new Basis(rot).Scaled(scl), pos);
        }

        public override void _ProcessModificationWithDelta(double delta)
        {
            Skeleton3D sk = GetSkeleton();
            HandIk src = Source != null && IsInstanceValid(Source) ? Source : this;
            if (sk == null || src.Weapon == null || !IsInstanceValid(src.Weapon) || !src.Weapon.IsInsideTree()) return;
            Solved.Clear();
            _gun = src._gun;
            float worst = float.NegativeInfinity;
            Transform3D skInv = sk.GlobalTransform.AffineInverse();
            Basis w = sk.GlobalBasis.Orthonormalized().Inverse() * src.Weapon.GlobalBasis.Orthonormalized();
            for (int s = 0; s < 2; s++)
            {
                Arm a = src._arms[s];
                float weight = s == 0 ? src.WeightR : src.WeightL;
                if (!a.Ok || !IsInstanceValid(a.Socket) || a.Up >= sk.GetBoneCount()) continue;
                Transform3D? grab = src.Grab[s];
                Basis hb = (grab is Transform3D g ? w * g.Basis.Orthonormalized() * a.S.Inverse() * a.Rel : w * a.Rel).Orthonormalized();
                Vector3 at = grab is Transform3D g2 ? src.Weapon.GlobalTransform * g2.Origin : a.Socket.GlobalPosition;
                _target[s] = at; _hasTarget[s] = true;
                Vector3 target = skInv * at - hb * a.Mount;
                bool mining = s == 0 && src.MiningFrame.HasValue;
                if (mining)
                {
                    var tool = skInv * src.MiningFrame.Value;
                    hb = (tool.Basis * MiningHand).Orthonormalized();
                    target = tool * new Vector3(.039f,.175f,.168f) - hb * new Vector3(-.007f,.108f,-.013f);
                }
                Vector3? shoulderAt = src.ShoulderAt[s] is Vector3 shw ? skInv * shw : null;
                if (src == this && AutoW[s] > 0f && Place != null && shoulderAt is Vector3 authored)
                {
                    Transform3D gw = sk.GlobalTransform;
                    Vector3? prev = _auto[s];
                    var hit = ShoulderSearch(sk, s, target, hb, (sh, el) => Place(s, gw * sh, gw * el) + (prev is Vector3 pv ? AutoStay * sh.DistanceTo(pv) * sk.GlobalBasis.Scale.X : 0f),
                        s == 0 ? AutoFlexR : 0f, s == 0 ? AutoDevR : 0f, 10f, 8f, 20, 40f);
                    if (hit is var (bs, _, _, _, be))
                    {
                        float k = prev is Vector3 ? 1f - Mathf.Exp(-AutoRate * (float)delta) : 1f;
                        _auto[s] = prev is Vector3 p0 ? p0.Lerp(bs, k) : bs;
                        _autoE[s] = _autoE[s] is Vector3 e0 && prev is Vector3 ? e0.Lerp(be, k) : be;
                    }
                    if (_auto[s] is Vector3 au) shoulderAt = authored.Lerp(au, Mathf.Clamp(AutoW[s], 0f, 1f));
                }
                else if (src == this) { _auto[s] = shoulderAt; _autoE[s] = null; }
                if (src != this && src._autoWorld[s] is Vector3 aw2) shoulderAt = skInv * aw2;
                if (src == this) _autoWorld[s] = shoulderAt is Vector3 sa ? sk.GlobalTransform * sa : null;
                // A shorter arm (char.player.f, char.ubc) cannot reach from a
                // shoulder set for the longest: draw it in along the line to
                // the hand until the arm reaches with 3% to spare.
                if (shoulderAt is Vector3 shr)
                {
                    float reach = 0.97f * (sk.GetBoneRest(a.Low).Origin.Length() + sk.GetBoneRest(a.Hand).Origin.Length());
                    Vector3 off = shr - target;
                    if (off.Length() > reach) shoulderAt = target + off.Normalized() * reach;
                }
                if (shoulderAt is Vector3 shs) MoveShoulder(sk, a, shs);
                _lastTarget[s] = target; _lastHb[s] = hb;
                // Reach counts a hand off the gun too (a reload): the gun must not drift out and back.
                Vector3? pole = src.Pole[s] is Vector3 pw ? skInv * pw : null;
                if (pole == null && src.Straight > 0f && MidOf(sk, a.Hand) is int mid)
                {
                    Vector3 clipElbow = sk.GetBoneGlobalPose(a.Low).Origin;
                    pole = clipElbow.Lerp(BestElbow(sk, a, target, hb, s == 0, clipElbow, src.InView), Mathf.Clamp(src.Straight, 0f, 1f));
                }
                // The automatic shoulder's elbow (the one its wrist was searched with) as the pole.
                // Guns only (AutoPole): the blades' own elbow search (Straight)
                // measured better through a swing -- 48 ulnar with this pole.
                if (src == this && AutoPole && AutoW[s] > 0f && _autoE[s] is Vector3 ae)
                    pole = (pole ?? sk.GetBoneGlobalPose(a.Low).Origin).Lerp(ae, Mathf.Clamp(AutoW[s], 0f, 1f));
                worst = Mathf.Max(worst, Solve(sk, a, target, hb, Mathf.Clamp(weight, 0f, 1f), Solved, pole));
                // The grip, by the same weight: a reload's clip owns the left fingers while it has the hand.
                float fw = Mathf.Clamp(weight, 0f, 1f);
                if (fw > 0f)
                    for (int i = 0; i < a.Fingers.Length; i++)
                        if (a.Fingers[i] < sk.GetBoneCount())
                            sk.SetBonePoseRotation(a.Fingers[i], fw >= 1f ? a.Grip[i] : sk.GetBonePoseRotation(a.Fingers[i]).Normalized().Slerp(a.Grip[i], fw));
                if (mining) WrapHandle(sk, a.Hand, skInv * src.MiningFrame.Value, src.MiningPress);
            }
            if (src == this) Short = float.IsNegativeInfinity(worst) ? 0f : worst;
        }

        // Optional Rivet playtest. Targets are in metres in the exported handle frame.
        internal Transform3D? MiningFrame;
        internal float MiningPress;
        private static Basis MiningHand
        {
            get
            {
                Vector3 fingers = new Vector3(.495f,-.055f,-.865f).Normalized();
                Vector3 side = Vector3.Forward.Slide(fingers).Normalized();
                var across = new Vector3(.77f,0,.64f).Normalized();
                return new Basis(side, fingers, side.Cross(fingers)) *
                    new Basis(across, Vector3.Up, across.Cross(Vector3.Up)).Transposed();
            }
        }

        private static void WrapHandle(Skeleton3D sk, int hand, Transform3D tool, float press)
        {
            void Bend(string name, Vector3 first, Vector3 second, Vector3 tip)
            {
                int parent = hand;
                for (int j = 1; j <= 3; j++)
                {
                    int bone = sk.FindBone(name + "_0" + j + "_r");
                    if (bone < 0 || sk.GetBoneParent(bone) != parent) return;
                    Transform3D p = sk.GetBoneGlobalPose(parent);
                    Transform3D rest = p * sk.GetBoneRest(bone);
                    Vector3 aim = tool * (j == 1 ? first : j == 2 ? second : tip) - rest.Origin;
                    if (aim.LengthSquared() < 1e-8f) return;
                    Basis align = new Basis(new Quaternion(rest.Basis.Y.Normalized(), aim.Normalized()));
                    sk.SetBonePoseRotation(bone, (p.Basis.Inverse() * align * rest.Basis).GetRotationQuaternion());
                    parent = bone;
                }
            }
            void Curl(string name, float z) => Bend(name, new Vector3(.034f,.14f,z),
                new Vector3(.005f,.13f,z), new Vector3(-.029f,.146f,z));
            Curl("index", .155f);
            Curl("middle", .182f);
            Curl("ring", .209f);
            Curl("pinky", .233f);
            Bend("thumb", new Vector3(-.032f,.18f,.169f), new Vector3(-.048f,.163f,.143f),
                new Vector3(-.052f + .014f * press,.15f,.115f));
        }

        private bool _gun;   // a rifle or pistol hold (Reference)
        private readonly Dictionary<int, int> _mid = new Dictionary<int, int>();
        /// <summary>The hand's middle_01 bone (by parent and prefix: imported names may carry `_2`); null when it has none.</summary>
        private int? MidOf(Skeleton3D sk, int hand)
        {
            if (!_mid.TryGetValue(hand, out int m))
            {
                m = -1;
                for (int b = 0; b < sk.GetBoneCount() && m < 0; b++)
                    if (sk.GetBoneParent(b) == hand && sk.GetBoneName(b).StartsWith("middle_01")) m = b;
                _mid[hand] = m;
            }
            return m >= 0 ? m : null;
        }

        /// <summary>The shortest turn taking direction `from` onto `to`.</summary>
        private static Basis Turn(Vector3 from, Vector3 to)
        {
            Vector3 f = from.Normalized(), t = to.Normalized(), ax = f.Cross(t);
            if (ax.LengthSquared() < 1e-12f) return Basis.Identity;
            return new Basis(ax.Normalized(), f.AngleTo(t));
        }

        /// <summary>
        /// Two bones: the shoulder stays, the elbow stays in the plane of
        /// shoulder, target and the clip's elbow, the wrist lands on the
        /// target (full extension when it is out of reach), the hand takes
        /// `hand`. Blended into the clip's local rotations by `weight`.
        /// </summary>
        private static float Solve(Skeleton3D sk, Arm a, Vector3 target, Basis hand, float weight, Dictionary<int, Transform3D> solved, Vector3? poleAt = null)
        {
            Transform3D gU = sk.GetBoneGlobalPose(a.Up), gL = sk.GetBoneGlobalPose(a.Low);
            int parent = sk.GetBoneParent(a.Up);
            Transform3D gP = parent >= 0 ? sk.GetBoneGlobalPose(parent) : Transform3D.Identity;
            Vector3 s = gU.Origin, e = gL.Origin, h = sk.GetBoneGlobalPose(a.Hand).Origin;
            float la = (e - s).Length(), lb = (h - e).Length();
            Vector3 st = target - s;
            float d = st.Length();
            if (la < 1e-5f || lb < 1e-5f || d < 1e-5f) return 0f;
            float over = (d - la - lb) * sk.GlobalBasis.Scale.X;   // metres, as the world sees it
            if (weight <= 0f) return over;
            Vector3 dir = st / d;
            d = Mathf.Clamp(d, Mathf.Abs(la - lb) + 1e-4f, la + lb - 1e-4f);
            Vector3 t = s + dir * d;
            // The clip's elbow (or the caller's point), off the shoulder-target line, is the pole.
            Vector3 toPole = poleAt is Vector3 pa ? pa - s : e - s;
            Vector3 pole = toPole - dir * toPole.Dot(dir);
            if (pole.LengthSquared() < 1e-10f) pole = gU.Basis.X - dir * gU.Basis.X.Dot(dir);
            pole = pole.Normalized();
            float x = (la * la - lb * lb + d * d) / (2f * d);
            Vector3 e2 = s + dir * x + pole * Mathf.Sqrt(Mathf.Max(la * la - x * x, 0f));

            Basis turnU = Turn(e - s, e2 - s);
            Basis bU = turnU * gU.Basis;
            Basis bL0 = turnU * gL.Basis;
            Basis bL = Turn(turnU * (h - e), t - e2) * bL0;
            Basis bH = hand.Scaled(sk.GetBoneGlobalPose(a.Hand).Basis.Scale);

            void Set(int bone, Basis parentGlobal, Basis global)
            {
                Quaternion want = (parentGlobal.Orthonormalized().Inverse() * global.Orthonormalized()).GetRotationQuaternion().Normalized();
                Quaternion now = sk.GetBonePoseRotation(bone).Normalized();
                sk.SetBonePoseRotation(bone, weight >= 1f ? want : now.Slerp(want, weight));
            }
            Set(a.Up, gP.Basis, bU);
            Set(a.Low, bU, bL);
            Set(a.Hand, bL, bH);
            solved[a.Up] = new Transform3D(bU, s);
            solved[a.Low] = new Transform3D(bL, e2);
            solved[a.Hand] = new Transform3D(bH, t);
            return over;
        }
    }
}
