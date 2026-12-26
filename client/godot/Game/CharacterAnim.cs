// Making bodies walk instead of slide.
//
// The models carry clips -- idle, walk, sprint, die -- retargeted onto them by
// art/tools/import_pack.mjs, and Godot's glTF importer puts them on an
// AnimationPlayer under the generated scene with no asset anywhere. This
// drives that player directly.
//
// Creatures carry fewer: some have no sprint, walk or die, a few only idle.
// A missing gait falls back to the next slower one, and a missing death is a
// procedural fall (see Fall).
//
// DRIVEN BY OBSERVED SPEED, not by a state flag on the wire. The protocol
// carries no gait: it sends positions, and remotes are drawn at an
// interpolated pose (see Entities.cs). So the speed that should pick the clip
// is precisely the speed the body APPEARS to move at on screen. Reading a
// movement state off the wire would be a second opinion about the same thing,
// free to disagree with what the player can see -- feet skating during a walk
// is exactly that disagreement.

using Godot;

namespace SpaceAdventure.Game
{
    /// <summary>
    /// Picks a clip for one body from how fast it is moving and whether it is
    /// dead, and cross-fades to it.
    /// </summary>
    public sealed class CharacterAnim
    {
        /// <summary>
        /// GDD "M1 on-foot movement": walk_speed 4.5 m/s, sprint_speed 7.5.
        /// The sprint cut sits between them so neither gait has to be hit
        /// exactly, and the walk cut is low enough that a body nudged by
        /// interpolation jitter does not twitch into a walk while standing.
        /// </summary>
        internal const float WalkAt = 0.35f;
        internal const float SprintAt = 6.0f;

        /// <summary>Clips that play once and hold: dying, flinching, a creature's attack, and the first-person fire and reload.</summary>
        internal static bool OneShot(string name) =>
            name == "die" || name == "revive" || name.StartsWith("fp_fire") || name.StartsWith("fp_reload") || name.StartsWith("hit")
            || name.StartsWith("jump") || name == "roll" || name == "climb" || name.StartsWith("land") || name.StartsWith("attack") || name.StartsWith("fp_attack") || name.StartsWith("act_") || name is "emote_yes" or "emote_no";

        /// <summary>
        /// Hold family suffix ("" or "_pistol"): `name + Class` when the body
        /// has it, else the plain clip.
        /// </summary>
        public string Class = "";

        internal static string Clip(AnimationPlayer p, string name, string cls) =>
            cls != "" && p.HasAnimation(name + cls) ? name + cls : name;

        /// <summary>
        /// The names of the clips the body carries. Drive asks for several of them for every body in every
        /// frame, and each question to the engine leaves a name for the collector to finish (#546).
        /// </summary>
        private readonly System.Collections.Generic.HashSet<string> _clips = new();
        private float? _die;
        private string Clip(string name) => Class != "" && _clips.Contains(name + Class) ? name + Class : name;

        private double _flinchUntil;

        /// <summary>
        /// The body was hit: a short flinch (`hit`, or `hit_armed` with the
        /// arms kept on the gun), then Drive takes over again. Never during
        /// death, and a burst re-starts it rather than stacking.
        /// </summary>
        public void Hit(double now)
        {
            if (_current == "die" || (Move != Sim.Move.None && HasMove(Move))) return;   // the flinch is a standing one
            string clip = Armed && _clips.Contains("hit_armed") ? Clip("hit_armed") : "hit";
            if (!_clips.Contains(clip) || OnTheMove(clip)) return;
            _player.SpeedScale = 1f;
            _player.Play(clip, 0.04);
            _player.Seek(0, true);
            _current = clip;
            _flinchUntil = now + _player.GetAnimation(clip).Length;
        }

        /// <summary>
        /// The body began an attack (the server's `attack` event, sent at the
        /// start of its wind-up): play `attack` once, then Drive takes over
        /// again, as after a flinch. Bodies without the clip ignore it.
        /// </summary>
        public void Attack(double now, string name = "attack")
        {
            // A body with a hand weapon swings its family's clip
            // (attack_melee, attack_spin_melee2h); a creature has a plain one.
            string clip = Armed ? Clip(name) : name;
            if (_current == "die" || !_clips.Contains(clip) || (Class != "_melee2h" && OnTheMove(clip))) return;
            _player.SpeedScale = 1f;
            _player.Play(clip, 0.06);
            _player.Seek(0, true);
            _current = clip;
            _flinchUntil = now + _player.GetAnimation(clip).Length;
        }

        /// <summary>How long one of the body's clips runs, s; 0 when it has none by that name.</summary>
        public double LengthOf(string clip) => _clips.Contains(clip) ? _player.GetAnimation(clip).Length : 0;

        /// <summary>A walking or running body keeps its legs going: a flinch or a swing shows from the waist up. (Not a two-hander's: its left hand has to let go in time, which ThirdPersonHold reads off the clip.)</summary>
        private bool OnTheMove(string clip) => _gait > 0 && !_wasDowned && _turns?.Acts?.Play(clip, whole: true) == true;

        /// <summary>The arms do something once, whatever the legs do: `act_throw`, `act_use`, `act_reach`.</summary>
        public void Act(string clip) => _turns?.Acts?.Play(clip);

        /// <summary>The loop a body standing still works in (`work_kneel`, `work_swing`) or shows itself in (`emote_*`), or "".</summary>
        public string Work = "";

        /// <summary>The clip moves only when Advance is called, not every frame.</summary>
        internal bool ByHand
        {
            set
            {
                var mode = value ? AnimationMixer.AnimationCallbackModeProcess.Manual : AnimationMixer.AnimationCallbackModeProcess.Idle;
                if (_player.CallbackModeProcess != mode) _player.CallbackModeProcess = mode;
            }
        }
        internal void Advance(double by) => _player.Advance(by);

        /// <summary>Long enough not to snap, short enough not to moonwalk.</summary>
        private const double Fade = 0.15;
        /// <summary>A weapon going down or coming up (docs/MOVES.md "Weapon swap").</summary>
        private const double DrawFade = ViewModel.SwapDown;
        private bool _armedLast;

        private readonly AnimationPlayer _player;
        private string _current;

        /// <summary>
        /// No die clip: the body lingers this long after death, tipping over
        /// in the first FallTime of it, instead of vanishing on the spot.
        /// </summary>
        private const float FallLinger = 1.2f;
        private const double FallTime = 0.5;
        private const float FallSink = 0.3f;

        private readonly Node3D _model;
        private Transform3D _rest;
        private double _fellAt = -1;

        /// <summary>
        /// How a player blends its clips. NOT deterministic: in that mode a
        /// cross-fade is rest + (new - rest) + w * (old - rest), the outgoing
        /// clip's pose ADDED to the incoming one, so at every clip change the
        /// arms flew out by their own offset from rest and came back over the
        /// fade (measured 2026-11-18: the first-person left hand 50 cm off the
        /// fore-end on each step off, 115 cm on each shot; `-uiMotion`).
        /// The plain mixer cross-fades properly but leaves a bone the new clip
        /// does not key where the last clip put it (a body revived from `die`
        /// played idle on its back, playtest 2026-10-01). So every clip must
        /// key every bone: the loader keeps rest-pose tracks
        /// (AssetRegistry.Generate) and art verify checks the GLBs. A model
        /// that breaks the rule anyway falls back to deterministic and says so.
        /// </summary>
        internal static void Mix(AnimationPlayer player)
        {
            int min = int.MaxValue, max = 0;
            foreach (string name in player.GetAnimationList())
            {
                int n = player.GetAnimation(name).GetTrackCount();
                min = Mathf.Min(min, n); max = Mathf.Max(max, n);
            }
            player.Deterministic = min != max;
            if (min != max) GD.Print($"anim: clips key {min}..{max} tracks under {player.GetParent()?.Name}; deterministic mix (clip changes will pop)");
        }

        private CharacterAnim(AnimationPlayer player, Node3D model)
        {
            _player = player;
            _model = model;
            if (model != null) _rest = model.Transform;
            Mix(_player);
            foreach (string name in _player.GetAnimationList()) _clips.Add(name);
            _timed = _clips.Contains("fp_idle");
            if (_timed && model != null) _turns = BodyTurn.For(model, player);
            // Everything loops except dying, which holds its last frame -- a
            // body that loops its own death animation is a bug you cannot unsee.
            foreach (string name in _player.GetAnimationList())
                _player.GetAnimation(name).LoopMode =
                    OneShot(name) ? Animation.LoopModeEnum.None : Animation.LoopModeEnum.Linear;
        }

        /// <summary>
        /// Wraps the AnimationPlayer under a freshly loaded model, or returns
        /// null when the model carries no clips -- the normal case for a prop.
        /// </summary>
        public static CharacterAnim For(Node model)
        {
            foreach (AnimationPlayer ap in AssetRegistry.Descendants<AnimationPlayer>(model))
                return ap.GetAnimationList().Length == 0 ? null : new CharacterAnim(ap, model as Node3D);
            return null;
        }

        /// <summary>
        /// How long the death clip runs, so a caller knows when a body has
        /// finished dying. With no death clip, the procedural fall's linger.
        /// </summary>
        public float DeathLength =>
            _clips.Contains("die") ? _die ??= (float)_player.GetAnimation("die").Length
            : _model != null ? FallLinger : 0f;

        /// <summary>
        /// Something in hand: the gaits switch to their "_armed" variants (arms
        /// in the aim pose) when the model carries them.
        /// </summary>
        public bool Armed;

        /// <summary>
        /// Seated: hold `sit`, `sit_drive` or `sit_armed` (with the weapon
        /// class suffix) instead of a gait.
        /// </summary>
        public void Sit(string clip)
        {
            string want = clip == "sit_armed" ? Clip(clip) : clip;
            if (want == _current || !_clips.Contains(want)) return;
            _player.SpeedScale = 1f;
            _player.Play(want, Fade);
            _current = want;
        }

        /// <summary>
        /// The clip now playing (null before the first Drive): third-person
        /// hand IK reads it to ease the support hand off for a death.
        /// </summary>
        public string Current => _current;

        /// <summary>
        /// Gait playback (Phase 27 task 6). The UAL `walk*` clips are a jog
        /// re-timed so the planted foot moves at 4.5 m/s, `sprint*` at 7.5
        /// (QA-STATUS "Phase 27 task 5"); played at one rate, a 2.25 m/s
        /// aimed walk or a 3 m/s gunner slid its feet 2x. So a gait plays at
        /// speed / its clip's speed, clamped, eased so the rate never steps.
        /// Idle and every one-shot (die, hit, attack) play at 1: their
        /// lengths are the server's timings and the corpse's linger.
        /// </summary>
        internal const float WalkClipSpeed = 4.5f, SprintClipSpeed = 7.5f;
        internal const float MinRate = 0.45f, MaxRate = 1.35f;
        /// <summary>Hysteresis under the WalkAt / SprintAt cuts: a body hovering at a cut does not flicker between gaits.</summary>
        internal const float WalkOff = 0.25f, SprintOff = 5.5f;
        /// <summary>How fast the rate follows the speed, 1/s (~0.17 s to close most of a change).</summary>
        private const float RateEase = 6f;

        /// <summary>The gaits are UAL's, timed to WalkClipSpeed / SprintClipSpeed (a human.py body).</summary>
        private readonly bool _timed;

        /// <summary>0 idle, 1 walk, 2 sprint: the gait last chosen, so the cuts have hysteresis.</summary>
        private int _gait;

        /// <summary>The gait (0 idle, 1 walk, 2 sprint) a body at `speed` takes, coming from gait `was`.</summary>
        internal static int GaitFor(float speed, int was) =>
            speed > SprintAt || (was == 2 && speed > SprintOff) ? 2
            : speed > WalkAt || (was >= 1 && speed > WalkOff) ? 1
            : 0;

        /// <summary>The playback rate a gait's clip wants at `speed` (1 for idle).</summary>
        internal static float RateFor(int gait, float speed) =>
            gait == 0 ? 1f : Mathf.Clamp(speed / (gait == 2 ? SprintClipSpeed : WalkClipSpeed), MinRate, MaxRate);

        /// <summary>The rate the player is playing at now (for the rig's gait log).</summary>
        public float Rate => _player.SpeedScale;

        /// <summary>Turns the legs the way the body moves and tilts it to where it looks; null for a body that is not on the human skeleton.</summary>
        private readonly BodyTurn _turns;

        /// <summary>Degrees the body looks up (another player's view, off the wire).</summary>
        public float Pitch;

        // ---- off the ground -------------------------------------------------
        /// <summary>
        /// A step down or a bump leaves the ground for a frame or two: only a
        /// body that rises like a jump, or has been off it this long, is in
        /// the air. A landing shows after a real fall, not after a kerb.
        /// </summary>
        internal const float JumpRise = 1f, FallAfter = 0.15f, LandAfter = 0.4f;

        private float? _rise;     // m/s up while off the ground, null on it
        private float _airFor;
        private bool _inAir;
        private string _airClip = "jump";

        /// <summary>Every frame before Drive, for a body on foot: how fast it rises (m/s) while its feet are off the ground, null on the ground.</summary>
        public void Air(float? rise) => _rise = rise;

        /// <summary>What a body off the ground plays, from how long it has been and how fast it rises: `jump`, `fall`, or null for not yet.</summary>
        internal static string AirStart(float airFor, float rise) => rise > JumpRise ? "jump" : airFor > FallAfter ? "fall" : null;

        /// <summary>The clip for a body in the air or just landed on its feet, or null for `ground`, the gait it would play.</summary>
        private string AirClip(string ground, float dt)
        {
            string hold = Armed ? "_armed" : "";
            if (_rise is float rise)
            {
                _airFor += dt;
                if (!_inAir)
                {
                    if (AirStart(_airFor, rise) is not string start || !_clips.Contains(start)) return null;
                    (_inAir, _airClip) = (true, start);
                }
                else if (_airClip == "jump" && _airFor > _player.GetAnimation("jump").Length + FallAfter) _airClip = "fall";
                return Clip(_airClip + hold);
            }
            bool landed = _inAir && _airFor > LandAfter;
            (_inAir, _airFor) = (false, 0f);
            if (!landed || !ground.StartsWith("idle")) return null;
            string land = Clip("land" + hold);
            if (!_clips.Contains(land)) return null;
            _flinchUntil = Clock.Now + _player.GetAnimation(land).Length;
            return land;
        }

        /// <summary>The body's Sim.Move (a player's row, or our own state).</summary>
        public byte Move;
        private static readonly string[] MoveClips = { "", "crouch_idle", "slide", "roll", "climb" };
        /// <summary>Whether the body can draw that move; without it keeps its gait.</summary>
        internal bool HasMove(byte move) => move < MoveClips.Length && _clips.Contains(MoveClips[move]);

        private float _swung;   // degrees the whole body is turned from its facing toward where it slides or rolls

        /// <summary>A slide or roll goes where the body travels, not where it looks; after it (null) the body turns back.</summary>
        private void Swing(Vector3? travel, float dt)
        {
            if (_model == null || (travel == null && _swung == 0f)) return;
            float to = travel is Vector3 v ? Mathf.Wrap(BodyTurn.Heading(_model.GlobalBasis, v) + _swung, -180f, 180f) : 0f;
            _swung = Mathf.Lerp(_swung, to, 1f - Mathf.Exp(-25f * dt));
            if (travel == null && Mathf.Abs(_swung) < 0.5f) _swung = 0f;
            _model.Transform = new Transform3D(new Basis(Vector3.Up, -Mathf.DegToRad(_swung)) * _rest.Basis, _rest.Origin);
        }

        /// <summary>
        /// How far the feet are under water, m (docs/FRONTIER.md "Water"), -1 until somebody has looked. Over
        /// Water.SwimDepth the body swims: prone at the surface with the crawl's
        /// arms, or upright, treading. The dead and the downed lie at the surface.
        /// </summary>
        public float Water = -1;
        /// <summary>A prone swimmer's back, a lying body and an upright one's feet, m under the surface; how far a prone one lies behind its place, so that its head stays there.</summary>
        internal const float ProneIn = 0.27f, LyingIn = 0.3f, UprightIn = (float)Sim.Water.BodyDraught, ProneBack = 0.6f;
        private const float StrokeRate = 1.3f;
        internal bool Swims => Water > Sim.Water.SwimDepth && Move != Sim.Move.Climb;
        private Vector3? _home;

        /// <summary>Metres to draw the body over its place, by how it lies in the water.</summary>
        internal static float Lift(float water, bool swims, bool lying, bool prone) =>
            lying ? Mathf.Max(water - LyingIn, 0f) : !swims ? 0f : water - (prone ? ProneIn : UprightIn);

        /// <summary>Moves the drawn body to the surface, or back onto its feet.</summary>
        private void Float(bool lying, bool prone, float dt)
        {
            if (_model == null || (_home == null && Water <= 0f)) return;
            Vector3 home = _home ??= _rest.Origin;
            Vector3 to = home + new Vector3(0, Lift(Water, Swims, lying, prone), 0) + (prone ? _rest.Basis.Z.Normalized() * ProneBack : Vector3.Zero);
            _rest.Origin = _rest.Origin.DistanceTo(to) < .002f ? to : _rest.Origin.Lerp(to, 1f - Mathf.Exp(-8f * dt));
            _model.Position = _rest.Origin;
            if (Water <= 0f && _rest.Origin == home) _home = null;
        }

        /// <summary>The gait the last Drive chose (0 idle, 1 walk, 2 sprint).</summary>
        public int Gait => _gait;

        /// <summary>
        /// Phase 31's downed body (arms pass 4): the clips human.py bakes for
        /// it -- `downed_idle` (prone, propped on an elbow, breathing),
        /// `crawl` (dragging forward, its hands and knees timed to
        /// CrawlClipSpeed) and `revive` (getting up, once). A body without
        /// them lies in its held death pose as before.
        /// </summary>
        internal const float CrawlClipSpeed = 0.8f;
        /// <summary>Under this observed speed a downed body lies still; over it, it crawls (with CrawlOff hysteresis).</summary>
        internal const float CrawlAt = 0.15f, CrawlOff = 0.08f;
        internal const float CrawlMinRate = 0.4f, CrawlMaxRate = 1.6f;

        /// <summary>The clip a downed body wants: crawl when moving (hysteresis on `wasCrawling`), else downed_idle.</summary>
        internal static string DownedClip(float speed, bool wasCrawling) =>
            speed > CrawlAt || (wasCrawling && speed > CrawlOff) ? "crawl" : "downed_idle";

        /// <summary>The crawl's playback rate at `speed`.</summary>
        internal static float CrawlRate(float speed) => Mathf.Clamp(speed / CrawlClipSpeed, CrawlMinRate, CrawlMaxRate);

        /// <summary>Down and past crawling; down and dragged by somebody; on its feet and dragging somebody (docs/MOVES.md).</summary>
        public bool Incap, Held, Dragging;

        /// <summary>How fast the two clips of a drag play at `speed` over the ground, signed for the one who walks: `drag` steps backward.</summary>
        internal static float DragRate(float speed) => Mathf.Clamp(speed / (float)Sim.Rules.DragSpeed, -MaxRate, MaxRate);

        private bool _wasDowned;

        /// <summary>True while the downed clips are playing (or the body lies held in its death pose for want of them).</summary>
        public bool Downed => _wasDowned;

        /// <summary>The body carries the downed set.</summary>
        public bool HasDownedClips => _clips.Contains("downed_idle") && _clips.Contains("crawl");

        /// <summary>Hold a lootable model at the end of its death animation, even on late join.</summary>
        internal void RestInDeathPose()
        {
            if (_clips.Contains("die"))
            {
                _player.Play("die", 0);
                _player.Seek(DeathLength, true);
            }
            else if (_model != null)
            {
                _fellAt = Clock.Now - FallTime;
                Fall(true);
            }
            _player.Pause();
        }

        /// <summary>
        /// Call every frame with the body's observed ground speed, and the way
        /// it moves (world space, any length; zero = the way it faces).
        /// </summary>
        public void Drive(float speed, bool dead, bool downed = false, Vector3 move = default)
        {
            float dt = Mathf.Max((float)Clock.Dt, 0f);
            bool dashing = !dead && !downed && Move > Sim.Move.Crouch && HasMove(Move);   // slide, roll or climb: the clip has the whole body
            bool swims = Swims && !dead && !downed && !dashing, prone = swims && _clips.Contains("crawl") && speed > (_current == "crawl" ? CrawlOff : 2 * CrawlAt);
            Float(dead || downed, prone, dt);
            Swing(prone || (dashing && Move != Sim.Move.Climb) ? move : null, dt);
            bool dragging = Dragging && !dead && !downed && _clips.Contains("drag") && _clips.Contains("drag_idle");
            bool stepping = !dead && !downed && !dashing && !dragging && !swims && !_inAir && GaitFor(speed, _gait) > 0 && Clock.Now >= _flinchUntil;
            _turns?.Look(dead || downed || dragging || swims ? 0f : Pitch, Armed && !swims && !Class.StartsWith("_melee"), dt);
            if (_turns?.Acts is ActLayer acts)
            {
                acts.Holding = !Armed ? ActLayer.Hands.Free : Class == "_melee" ? ActLayer.Hands.Left : ActLayer.Hands.Hold;
                if (dead || downed || dashing || dragging || swims) acts.Stop();
            }
            bool back = _turns != null && _turns.Aim(stepping ? move : null, dt);
            if (downed && !dead && HasDownedClips)
            {
                _wasDowned = true;
                string d = Held && _clips.Contains("dragged") ? "dragged" : (Held || Incap) && _clips.Contains("incap") ? "incap" : DownedClip(speed, _current == "crawl");
                float k_ = 1f - Mathf.Exp(-RateEase * Mathf.Max((float)Clock.Dt, 0f));
                _player.SpeedScale = Mathf.Lerp(_player.SpeedScale, d == "crawl" ? CrawlRate(speed) : d == "dragged" ? DragRate(speed) : 1f, k_);
                if (d == _current) return;
                // From the belly to the back the server turns it end for end, so that
                // its head stays where it was: no slow blend, or the head sweeps round.
                bool over = d == "incap" && _current is "crawl" or "downed_idle";
                _player.Play(d, over ? 0.08 : _current is "crawl" or "downed_idle" ? Fade : 0.3);
                _current = d;
                return;
            }
            if (_wasDowned)
            {
                _wasDowned = false;
                // Up again (revived): get up once, then the gaits take over.
                if (!dead && _clips.Contains("revive"))
                {
                    _player.SpeedScale = 1f;
                    _player.Play("revive", 0.1);
                    _player.Seek(0, true);
                    _current = "revive";
                    _flinchUntil = Clock.Now + _player.GetAnimation("revive").Length;
                    return;
                }
            }
            if (dashing)
            {
                string dash = MoveClips[Move];
                _player.SpeedScale = 1f;
                _flinchUntil = 0;
                if (dash != _current) _player.Play(dash, 0.08);
                _current = dash;
                return;
            }
            if (dragging)
            {
                Vector3 ahead = _model == null ? Vector3.Zero : -_model.GlobalBasis.Z.Normalized();
                string d = speed > CrawlAt || (_current == "drag" && speed > CrawlOff) ? "drag" : "drag_idle";
                float to = d == "drag" ? DragRate(move.Dot(ahead) > 0 ? -speed : speed) : 1f;
                _player.SpeedScale = Mathf.Lerp(_player.SpeedScale, to, 1f - Mathf.Exp(-RateEase * dt));
                _flinchUntil = 0;
                if (d != _current) _player.Play(d, _current is "drag" or "drag_idle" ? Fade : 0.3);
                _current = d;
                return;
            }
            if (swims && _clips.Contains("fall") && (prone || _clips.Contains("crawl")))
            {
                string stroke = prone ? "crawl" : "fall";
                _player.SpeedScale = Mathf.Lerp(_player.SpeedScale, prone ? StrokeRate : 0.6f, 1f - Mathf.Exp(-RateEase * dt));
                (_flinchUntil, _inAir, _airFor, _gait) = (0, false, 0f, 0);
                if (stroke != _current) _player.Play(stroke, 0.35);
                _current = stroke;
                return;
            }
            bool fall = !_clips.Contains("die") && _model != null;
            if (fall) Fall(dead);
            _gait = dead ? 0 : GaitFor(speed, _gait);
            string want = dead ? (fall ? "idle" : "die")
                        : _gait == 2 ? "sprint"
                        : _gait == 1 ? "walk"
                        : "idle";
            int gait = _gait;
            if (want == "sprint" && !_clips.Contains(want)) { want = "walk"; gait = 1; }
            if (want == "walk" && !_clips.Contains(want)) { want = "idle"; gait = 0; }
            bool crouched = !dead && Move == Sim.Move.Crouch && HasMove(Move);
            if (crouched) want = _gait > 0 ? "crouch_walk" : "crouch_idle";
            if (Armed && !dead && _clips.Contains(want + "_armed")) want = Clip(want + "_armed");
            if (Work != "" && !dead && gait == 0 && _clips.Contains(Work)) want = Work;
            bool flinching = !dead && Clock.Now < _flinchUntil;
            if (dead || flinching) _player.SpeedScale = 1f;   // one-shots run at their own length (a slowed die outlived its linger)
            else
            {
                // Only the bodies human.py builds carry gaits timed to a ground
                // speed (they also carry the fp_* set); a creature's clips come
                // from its pack at their own pace and keep it.
                float to = _timed ? (crouched && gait > 0 ? Mathf.Clamp(speed / (float)Sim.Move.CrouchSpeed, MinRate, MaxRate) : RateFor(gait, speed)) * (back ? -1f : 1f) : 1f;
                float k = 1f - Mathf.Exp(-RateEase * Mathf.Max((float)Clock.Dt, 0f));
                _player.SpeedScale = Mathf.Lerp(_player.SpeedScale, to, k);
            }
            if (flinching) return;   // let the flinch finish
            if (!dead && AirClip(want, dt) is string air)
            {
                _player.SpeedScale = 1f;
                want = air;
            }
            if (want == _current) return;
            if (!_clips.Contains(want)) return;
            _player.Play(want, Armed != _armedLast ? DrawFade : Fade);
            _armedLast = Armed;
            _current = want;
        }

        /// <summary>
        /// A death with no clip: tip 90 degrees about the model's right axis
        /// while sinking FallSink, eased in like a fall, then hold until the
        /// body is hidden. Alive again (respawn) puts the model back.
        /// </summary>
        private void Fall(bool dead)
        {
            if (!dead)
            {
                if (_fellAt >= 0) _model.Transform = _rest;
                _fellAt = -1;
                return;
            }
            if (_fellAt < 0) _fellAt = Clock.Now;
            float t = Mathf.Clamp((float)((Clock.Now - _fellAt) / FallTime), 0f, 1f);
            float e = t * t;
            _model.Transform = _rest * new Transform3D(
                new Basis(Vector3.Right, -Mathf.Pi / 2 * e), new Vector3(0, -FallSink * e, 0));
        }
    }
}
