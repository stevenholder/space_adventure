// The character select (docs/GDD.md "Character select", Phase 16): the
// game-canvas screen PLAY opens before any world exists.
//
// Three parts, the launcher's shape. `Characters` is the pure model -- the
// four states, the create form, the body-id table and the server's name rule
// -- with no engine types, so -selftest walks it. `CharactersView` draws it at
// the 1920×1080 UI base: an opaque list column on the left, a transparent
// right side the stage shows through. `CharacterStage` is that stage: the
// body on the observation deck, turning when dragged, drawn by its
// own camera in the MAIN viewport (gl_compat draws SubViewports unlit).

using System;
using System.Collections.Generic;
using System.Text;
using Godot;

namespace SpaceAdventure.Game.UI
{
    /// <summary>One row of `GET /api/characters`.</summary>
    public sealed class CharacterRow
    {
        public string Token, Name, Body, Hair;
        /// <summary>Phase 21 palette ids; an old server sends none (the defaults, the bodies as baked).</summary>
        public string Skin = Palette.DefaultSkin, Suit = Palette.DefaultSuit;
        public long Credits, LastSeenMs;
    }

    /// <summary>The character select's model: events in, what to draw out.</summary>
    public sealed class Characters
    {
        public enum State { Loading, List, Create, Failed }

        public const int MaxCharacters = 5;

        private readonly List<CharacterRow> _rows = new List<CharacterRow>();

        public State Now { get; private set; } = State.Loading;
        public IReadOnlyList<CharacterRow> Rows => _rows;
        /// <summary>The selected row, −1 for none.</summary>
        public int Selected { get; private set; } = -1;
        /// <summary>The Failed line, or the create form's server reason; "" otherwise.</summary>
        public string Reason { get; private set; } = "";
        /// <summary>
        /// The list's line about the last PLAY (#216: <see cref="AlreadyPlaying"/>),
        /// "" for none. Set before the rows load and kept by <see cref="Loaded"/>;
        /// the next PLAY opens a fresh model, so it lasts until then.
        /// </summary>
        public string Notice { get; set; } = "";
        /// <summary>The token <see cref="Loaded"/> selects if it is listed (the row the Notice is about), null for row 0.</summary>
        public string SelectToken { get; set; }

        /// <summary>#216: PLAY was closed 4001 -- the character is still in the world on another connection.</summary>
        public const string AlreadyPlaying = "THIS CHARACTER IS ALREADY PLAYING · try again in a few seconds";

        // The create form.
        public string Name { get; private set; } = "";
        public bool Female { get; private set; }
        public string Hair { get; private set; } = DefaultHair;
        public string Skin { get; private set; } = Palette.DefaultSkin;
        public string Suit { get; private set; } = Palette.DefaultSuit;

        /// <summary>The row the form edits (Phase 18), null when it creates.</summary>
        public CharacterRow Editing { get; private set; }
        /// <summary>DELETE was pressed: the form asks `DELETE &lt;NAME&gt;?` inline.</summary>
        public bool Deleting { get; private set; }

        /// <summary>The list arrived: one or more pre-selects the first, none opens the form.</summary>
        public void Loaded(IReadOnlyList<CharacterRow> rows)
        {
            _rows.Clear();
            if (rows != null)
                foreach (CharacterRow r in rows)
                    if (r != null) _rows.Add(r);
            Reason = "";
            if (_rows.Count == 0)
            {
                Selected = -1;
                NewCharacter();
                return;
            }
            Selected = Math.Max(0, IndexOf(SelectToken));
            Now = State.List;
        }

        public void Fail(string reason)
        {
            Reason = reason ?? "";
            Now = State.Failed;
        }

        public void Select(int i)
        {
            if (i >= 0 && i < _rows.Count) Selected = i;
        }

        public void NewCharacter()
        {
            Editing = null;
            Deleting = false;
            Name = "";
            Build = BodyBuild.Preset('B');
            Female = false;
            Hair = DefaultHair;
            Skin = Palette.DefaultSkin;
            Suit = Palette.DefaultSuit;
            Reason = "";
            Now = State.Create;
        }

        public void SetName(string s) => Name = s ?? "";
        public BodyBuild Build { get; private set; }
        public void SetBuild(BodyBuild value)
        {
            if (Editing != null && Female != (value.Frame == 'C')) return;
            Female = value.Frame == 'C';
            Build = value;
        }
        public void SetFemale(bool f)
        {
            if (Female != f && Build != default) Build = BodyBuild.Preset(f ? 'C' : 'B');
            Female = f;
        }
        /// <summary>Any id; an unknown one shows as itself and the server answers `bad hair`.</summary>
        public void SetHair(string id) => Hair = string.IsNullOrEmpty(id) ? DefaultHair : id;
        public void NextHair() => Hair = HairStyles[(HairIndex(Hair) + 1) % HairStyles.Length].id;
        public void PrevHair() => Hair = HairStyles[(HairIndex(Hair) + HairStyles.Length - 1) % HairStyles.Length].id;

        // SKIN and SUIT (Phase 21): cycles over the manifest's palettes, like HAIR.
        /// <summary>Any id; an unknown one shows as itself and the server answers `bad skin`.</summary>
        public void SetSkin(string id) => Skin = string.IsNullOrEmpty(id) ? Palette.DefaultSkin : id;
        public void SetSuit(string id) => Suit = string.IsNullOrEmpty(id) ? Palette.DefaultSuit : id;
        public void NextSkin() => Skin = Step("skin", Skin, +1);
        public void PrevSkin() => Skin = Step("skin", Skin, -1);
        public void NextSuit() => Suit = Step("suit", Suit, +1);
        public void PrevSuit() => Suit = Step("suit", Suit, -1);

        private static string Step(string slot, string id, int dir)
        {
            List<Swatch> list = Palette.For(slot);
            if (list == null || list.Count == 0) return id;
            int n = list.Count;
            return list[((Palette.IndexOf(slot, id) + dir) % n + n) % n].Id;
        }

        /// <summary>The swatch's caption: "BROWN" for skin.06; an unknown id as itself.</summary>
        public static string SwatchLabel(string slot, string id)
        {
            List<Swatch> list = Palette.For(slot);
            if (list != null)
                foreach (Swatch sw in list)
                    if (sw.Id == id)
                    {
                        // "fair, warm (the bake's own tone)" → "FAIR, WARM"; the
                        // suit's default reads by its colour, SLATE.
                        string name = sw.Name ?? id;
                        int paren = name.IndexOf(" (", StringComparison.Ordinal);
                        if (paren > 0) name = name.Substring(0, paren);
                        if (slot == "suit" && name.StartsWith("the ", StringComparison.Ordinal)) name = id.Substring(id.IndexOf('.') + 1);
                        return name.ToUpperInvariant();
                    }
            return id ?? "";
        }

        /// <summary>The swatch's colour, or null for an unknown id.</summary>
        public static Color? SwatchColor(string slot, string id)
        {
            List<Swatch> list = Palette.For(slot);
            if (list != null) foreach (Swatch sw in list) if (sw.Id == id) return sw.Tone;
            return null;
        }

        /// <summary>EDIT on row i: the form, prefilled, in edit mode (the body rows hidden).</summary>
        public void Edit(int i)
        {
            if (i < 0 || i >= _rows.Count) return;
            CharacterRow row = _rows[i];
            Selected = i;
            Editing = row;
            Deleting = false;
            Name = row.Name ?? "";
            Build = BodyBuild.Parse(BodyBuild.PlayerId(row.Body));
            Female = BodyBuild.Asset(BodyBuild.PlayerId(row.Body)) == "char.player.f";
            Hair = string.IsNullOrEmpty(row.Hair) ? "hair.none" : row.Hair;
            Skin = RowSkin(row);
            Suit = RowSuit(row);
            Reason = "";
            Now = State.Create;
        }

        /// <summary>Edit mode: the name, the hair, the skin or the suit differs from the row.</summary>
        public bool Dirty => Editing != null &&
            (Name != (Editing.Name ?? "") || Hair != (string.IsNullOrEmpty(Editing.Hair) ? "hair.none" : Editing.Hair)
             || StageBody != BodyBuild.PlayerId(Editing.Body) || Skin != RowSkin(Editing) || Suit != RowSuit(Editing));

        private static string RowSkin(CharacterRow r) => string.IsNullOrEmpty(r?.Skin) ? Palette.DefaultSkin : r.Skin;
        private static string RowSuit(CharacterRow r) => string.IsNullOrEmpty(r?.Suit) ? Palette.DefaultSuit : r.Suit;

        public void AskDelete() { if (Now == State.Create && Editing != null) Deleting = true; }
        public void KeepIt() => Deleting = false;

        /// <summary>The PATCH answered with the row: it replaces the edited one in place, selected.</summary>
        public void Saved(CharacterRow row)
        {
            if (row != null)
            {
                int i = IndexOf(row.Token ?? Editing?.Token);
                if (i < 0 && Editing != null) i = _rows.IndexOf(Editing);
                if (i >= 0) { _rows[i] = row; Selected = i; }
            }
            Editing = null;
            Deleting = false;
            Reason = "";
            Now = State.List;
        }

        /// <summary>The DELETE answered: the row goes, the next (or previous) is selected, none left opens the form.</summary>
        public void Deleted(string token)
        {
            int i = IndexOf(token);
            if (i >= 0) _rows.RemoveAt(i);
            Editing = null;
            Deleting = false;
            Reason = "";
            if (_rows.Count == 0)
            {
                Selected = -1;
                NewCharacter();
                return;
            }
            if (i >= 0) Selected = Math.Min(i, _rows.Count - 1);
            else Selected = Math.Clamp(Selected, 0, _rows.Count - 1);
            Now = State.List;
        }

        private int IndexOf(string token)
        {
            if (token == null) return -1;
            for (int i = 0; i < _rows.Count; i++)
                if (_rows[i].Token == token) return i;
            return -1;
        }

        /// <summary>Back to the list; with no rows PLAY simply stays dark.</summary>
        public void Cancel()
        {
            Editing = null;
            Deleting = false;
            Reason = "";
            Now = State.List;
        }

        public void Created(CharacterRow row)
        {
            if (row != null)
            {
                _rows.Add(row);
                Selected = _rows.Count - 1;
            }
            Reason = "";
            Now = State.List;
        }

        /// <summary>The POST (or PATCH/DELETE) answered `status` with `body`: the form stays, the reason under it.</summary>
        public void CreateFailed(int status, string body)
        {
            Deleting = false;
            string b = (body ?? "").ToLowerInvariant();
            Reason = status switch
            {
                409 when b.Contains("name taken") => "NAME TAKEN",
                409 when b.Contains("in the game") => "STILL IN THE GAME. TRY AGAIN",
                409 when b.Contains("character limit") => "CHARACTER LIMIT",
                400 when b.Contains("bad name") => "BAD NAME",
                400 when b.Contains("bad body") => "BAD BODY",
                400 when b.Contains("bad hair") => "BAD HAIR",
                400 when b.Contains("bad skin") => "BAD SKIN",
                400 when b.Contains("bad suit") => "BAD SUIT",
                401 => "SIGNED OUT",
                404 => "NO SUCH CHARACTER",
                _ => Editing != null ? "COULD NOT SAVE" : "COULD NOT CREATE",
            };
            Now = State.Create;
        }

        // ---- hair (GDD "Faces and hair") -----------------------------------

        /// <summary>The HAIR row's order. Every style has a separate fit for each body.</summary>
        public static readonly (string id, string label)[] HairStyles =
        {
            ("hair.none", "NONE"),
            ("hair.buzzed", "BUZZED"),
            ("hair.buzzed_female", "BUZZED F"),
            ("hair.fade", "BUZZ FADE"),
            ("hair.waves", "WAVES"),
            ("hair.crop", "CURLY CROP"),
            ("hair.high_bun", "HIGH BUN"),
            ("hair.sweep", "SWEEP"),
            ("hair.simple_parted", "PARTED"),
            ("hair.long", "LONG"),
            ("hair.buns", "BUNS"),
            ("hair.beard", "BEARD"),
        };

        /// <summary>A new character's hair: the first real style, so the stage looks finished.</summary>
        public static readonly string DefaultHair = HairStyles[1].id;

        /// <summary>The style's index; an unknown id cycles as if it were NONE.</summary>
        public static int HairIndex(string id)
        {
            for (int i = 0; i < HairStyles.Length; i++)
                if (HairStyles[i].id == id) return i;
            return 0;
        }

        /// <summary>"LONG" for hair.long; an unknown id as itself.</summary>
        public static string HairLabel(string id)
        {
            foreach (var (hid, label) in HairStyles)
                if (hid == id) return label;
            return id ?? "";
        }


        /// <summary>
        /// The server's rule (web.go nameOK): 3–16 runes of letters, digits,
        /// space, `-`, `'`; no leading, trailing or double space. Also at most
        /// 24 UTF-8 bytes, SanitizeName's cap, so a name that passes here is
        /// never silently cut there.
        /// </summary>
        public static bool NameOk(string s)
        {
            if (string.IsNullOrEmpty(s)) return false;
            if (s.Trim() != s || s.Contains("  ")) return false;
            if (Encoding.UTF8.GetByteCount(s) > 24) return false;
            int n = 0;
            foreach (Rune r in s.EnumerateRunes())
            {
                n++;
                if (!Rune.IsLetter(r) && !Rune.IsDigit(r) && r.Value != ' ' && r.Value != '-' && r.Value != '\'')
                    return false;
            }
            return n >= 3 && n <= 16;
        }

        public bool CanCreate => Now == State.Create && Editing == null && NameOk(Name);
        public bool CanSave => Now == State.Create && Editing != null && Dirty && NameOk(Name);
        public bool CanPlay => Now == State.List && Selected >= 0 && Selected < _rows.Count;
        public bool CanNew => _rows.Count < MaxCharacters;

        /// <summary>The body the stage shows, or null for an empty stage.</summary>
        public string StageBody => Now switch
        {
            State.Create when Build != default => Build.Id,
            State.Create when Editing != null => Editing.Body,
            State.Create => BodyBuild.Preset(Female ? 'C' : 'B').Id,
            State.List when Selected >= 0 && Selected < _rows.Count => BodyBuild.PlayerId(_rows[Selected].Body),
            _ => null,
        };

        /// <summary>The hair the stage shows with StageBody, or null.</summary>
        public string StageHair => Now switch
        {
            State.Create => Hair,
            State.List when Selected >= 0 && Selected < _rows.Count => _rows[Selected].Hair,
            _ => null,
        };

        /// <summary>The skin the stage shows with StageBody, or null.</summary>
        public string StageSkin => Now switch
        {
            State.Create => Skin,
            State.List when Selected >= 0 && Selected < _rows.Count => RowSkin(_rows[Selected]),
            _ => null,
        };

        /// <summary>The suit the stage shows with StageBody, or null.</summary>
        public string StageSuit => Now switch
        {
            State.Create => Suit,
            State.List when Selected >= 0 && Selected < _rows.Count => RowSuit(_rows[Selected]),
            _ => null,
        };

        /// <summary>"just now", "N min ago", "N h ago", "N d ago"; "never" for no time.</summary>
        public static string Relative(long lastSeenMs, long nowMs)
        {
            if (lastSeenMs <= 0) return "never";
            long s = Math.Max(0, (nowMs - lastSeenMs) / 1000);
            if (s < 60) return "just now";
            if (s < 3600) return $"{s / 60} min ago";
            if (s < 86400) return $"{s / 3600} h ago";
            return $"{s / 86400} d ago";
        }
    }

    /// <summary>The character select's controls, on the game canvas.</summary>
    public sealed class CharactersView
    {
        /// <summary>The list column's share of the screen; the stage has the rest.</summary>
        public const float ListShare = 0.375f;
        /// <summary>Horizontal drag across the stage side, in pixels; Boot turns the stage body with it.</summary>
        public Action<float> OnStageDrag { get; set; }
        public Action<float> OnStageZoom { get; set; }
        /// <summary>EXIT GAME: Boot quits the tree.</summary>
        public Action OnExit { get; set; }

        private readonly Control _root;
        private readonly Action<int> _onSelect;
        private readonly Control _loading, _list, _create, _failed;
        private readonly VBoxContainer _rowsBox;
        private readonly Button _new, _edit, _play, _signOut;
        private readonly LineEdit _name;
        private readonly Button _male, _female, _createBtn, _deleteBtn;
        private readonly Label _heading, _count, _rotate;
        private readonly Label _createReason, _failReason, _listNotice, _hair, _confirmLine, _skin, _suit;
        private readonly ColorRect _skinSwatch, _suitSwatch;
        private readonly BodyTriangle _triangle;
        private readonly Button[] _frames = new Button[3];
        private readonly Control _bodyRows, _formButtons, _confirm;
        private readonly Action _onCreate, _onSave;
        private Characters _model;

        private readonly List<(PanelContainer box, Label last, StyleBoxFlat frame)> _rowViews = new();
        private string _rowsKey;
        private Characters.State? _lastState;

        public CharactersView(Control parent,
            Action onPlay, Action onNew, Action onCreate, Action onCancel, Action onSignOut, Action onRetry,
            Action<int> onSelect, Action<string> onName, Action<bool> onFemale,
            Action onHairPrev, Action onHairNext,
            Action<int> onEdit, Action onSave, Action onDelete, Action onConfirmDelete, Action onKeep,
            Action onSkinPrev = null, Action onSkinNext = null, Action onSuitPrev = null, Action onSuitNext = null)
        {
            _onSelect = onSelect;
            _onCreate = onCreate;
            _onSave = onSave;

            // Full-rect and transparent; the right side passes the mouse on.
            _root = new Control { Name = "characters", MouseFilter = Control.MouseFilterEnum.Ignore };
            _root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
            parent.AddChild(_root);

            // The roster covers the left edge of the stage.
            var column = new ColorRect { Name = "list", Color = Color.FromHtml("#0D1926"), MouseFilter = Control.MouseFilterEnum.Stop };
            column.AnchorLeft = 0; column.AnchorTop = 0; column.AnchorBottom = 1; column.AnchorRight = ListShare;
            column.OffsetLeft = column.OffsetTop = column.OffsetRight = column.OffsetBottom = 0;
            _root.AddChild(column);
            var edge = new ColorRect { Color = Color.FromHtml("#385064"), MouseFilter = Control.MouseFilterEnum.Ignore };
            edge.AnchorLeft = 1; edge.AnchorRight = 1; edge.AnchorTop = 0; edge.AnchorBottom = 1;
            edge.OffsetLeft = -2; edge.OffsetRight = 0;
            column.AddChild(edge);

            // The stage side: transparent, catches a left-button drag and
            // reports its horizontal travel (the stage turns the body).
            var stage = new Control { Name = "stage", MouseFilter = Control.MouseFilterEnum.Stop, MouseDefaultCursorShape = Control.CursorShape.Drag };
            stage.AnchorLeft = ListShare; stage.AnchorRight = 1; stage.AnchorTop = 0; stage.AnchorBottom = 1;
            stage.OffsetLeft = stage.OffsetTop = stage.OffsetRight = stage.OffsetBottom = 0;
            stage.GuiInput += e =>
            {
                if (e is InputEventMouseButton { Pressed: true } wheel)
                {
                    if (wheel.ButtonIndex == MouseButton.WheelUp) OnStageZoom?.Invoke(.2f);
                    if (wheel.ButtonIndex == MouseButton.WheelDown) OnStageZoom?.Invoke(-.2f);
                }
                if (e is InputEventMouseMotion m && (m.ButtonMask & MouseButtonMask.Left) != 0) OnStageDrag?.Invoke(m.Relative.X);
            };
            _root.AddChild(stage);
            _rotate = Styles.Display_("DRAG TO ROTATE   ·   SCROLL TO ZOOM", 16, Styles.Cream);
            Styles.LetterSpacing(_rotate, 3);
            _rotate.SetAnchorsPreset(Control.LayoutPreset.BottomWide);
            _rotate.OffsetTop = -52;
            _rotate.HorizontalAlignment = HorizontalAlignment.Center;
            _rotate.MouseFilter = Control.MouseFilterEnum.Ignore;
            stage.AddChild(_rotate);

            var margin = new MarginContainer();
            margin.SetAnchorsPreset(Control.LayoutPreset.FullRect);
            margin.AddThemeConstantOverride("margin_left", 64);
            margin.AddThemeConstantOverride("margin_right", 64);
            margin.AddThemeConstantOverride("margin_top", 44);
            margin.AddThemeConstantOverride("margin_bottom", 44);
            column.AddChild(margin);
            var page = Styles.Column(14);
            margin.AddChild(page);

            var brand = Styles.Display_("SUNWARD DIVIDE", 22, Styles.Amber);
            Styles.LetterSpacing(brand, 5);
            page.AddChild(brand);
            var header = Styles.Row(12);
            _heading = Styles.Display_("CHARACTERS", 54, Styles.Cream);
            header.AddChild(Styles.Grow(_heading));
            _count = Styles.Display_("", 24, Styles.Dust);
            _count.VerticalAlignment = VerticalAlignment.Center;
            header.AddChild(_count);
            page.AddChild(header);
            var rule = Styles.Rule();
            rule.Color = Styles.Steel;
            rule.CustomMinimumSize = new Vector2(0, 3);
            page.AddChild(rule);
            page.AddChild(Styles.Gap(10));

            // ---- Loading
            var loading = new CenterContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill, MouseFilter = Control.MouseFilterEnum.Ignore };
            loading.AddChild(Styles.Display_("LOADING CHARACTERS…", 30, Styles.Dust));
            _loading = loading;
            page.AddChild(loading);

            // ---- List
            var list = Styles.Column(14);
            list.SizeFlagsVertical = Control.SizeFlags.ExpandFill;
            _list = list;
            page.AddChild(list);
            _rowsBox = Styles.Column(12);
            list.AddChild(_rowsBox);
            list.AddChild(new Control { SizeFlagsVertical = Control.SizeFlags.ExpandFill, MouseFilter = Control.MouseFilterEnum.Ignore });
            // NEW CHARACTER grows; EDIT (Phase 18) beside it, fixed, on the selected row.
            var newRow = Styles.Row(10);
            _new = Secondary("NEW CHARACTER", 20, 52, onNew);
            newRow.AddChild(Styles.Grow(_new));
            _edit = Secondary("EDIT", 20, 52, () => { if (_model != null && _model.CanPlay) onEdit?.Invoke(_model.Selected); });
            _edit.CustomMinimumSize = new Vector2(160, 52);
            newRow.AddChild(_edit);
            list.AddChild(newRow);
            // #216: why the last PLAY came back (already playing); empty and hidden otherwise.
            _listNotice = Styles.Display_("", 22, Styles.Danger);
            _listNotice.AutowrapMode = TextServer.AutowrapMode.WordSmart;
            list.AddChild(_listNotice);
            _play = Primary("PLAY", 34, 84, onPlay);
            list.AddChild(_play);
            var outRow = Styles.Row(0);
            _signOut = Secondary("SIGN OUT", 16, 40, onSignOut);
            _signOut.CustomMinimumSize = new Vector2(180, 40);
            outRow.AddChild(_signOut);
            outRow.AddChild(Styles.Grow(new Control { MouseFilter = Control.MouseFilterEnum.Ignore }));
            // EXIT GAME on the far right: the launcher's QUIT, reachable from here too.
            var exit = Secondary("EXIT GAME", 16, 40, () => OnExit?.Invoke());
            exit.CustomMinimumSize = new Vector2(180, 40);
            outRow.AddChild(exit);
            list.AddChild(Styles.Gap(4));
            list.AddChild(outRow);

            // ---- Create
            var create = Styles.Column(12);
            create.SizeFlagsVertical = Control.SizeFlags.ExpandFill;
            var scroll = new ScrollContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill,
                HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
            create.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            _create = scroll;
            page.AddChild(scroll);
            scroll.AddChild(create);
            create.AddChild(FieldLabel("NAME"));
            _name = new LineEdit { PlaceholderText = "3–16 letters, digits, space - '", MaxLength = 16, CustomMinimumSize = new Vector2(0, 60) };
            _name.AddThemeFontSizeOverride("font_size", 26);
            if (Styles.Display != null) _name.AddThemeFontOverride("font", Styles.Display);
            _name.AddThemeColorOverride("font_color", Styles.Cream);
            _name.AddThemeColorOverride("font_placeholder_color", new Color(Styles.Dust, 0.9f));
            _name.AddThemeColorOverride("caret_color", Styles.Amber);
            foreach (var (state, border) in new[] { ("normal", Styles.Ink), ("focus", Styles.Amber), ("read_only", Styles.Ink) })
            {
                var sb = new StyleBoxFlat { BgColor = Styles.Ink, BorderColor = border, ContentMarginLeft = 14, ContentMarginRight = 14 };
                sb.SetBorderWidthAll(state == "focus" ? 3 : 2);
                if (state == "normal") sb.BorderColor = Styles.Steel;
                _name.AddThemeStyleboxOverride(state, sb);
            }
            _name.TextChanged += s => onName?.Invoke(s);
            _name.TextSubmitted += _ =>
            {
                if (_model == null) return;
                if (_model.CanCreate) _onCreate?.Invoke();
                else if (_model.CanSave) _onSave?.Invoke();
            };
            create.AddChild(_name);
            create.AddChild(Styles.Gap(8));

            // Gender stays fixed in edit mode. The build remains editable.
            var bodyRows = Styles.Column(12);
            _bodyRows = bodyRows;
            create.AddChild(bodyRows);
            bodyRows.AddChild(FieldLabel("GENDER"));
            var genders = Styles.Row(10);
            _male = Toggle("MALE", () => onFemale?.Invoke(false));
            _female = Toggle("FEMALE", () => onFemale?.Invoke(true));
            _male.CustomMinimumSize = _female.CustomMinimumSize = new Vector2(120, 56);
            genders.AddChild(Styles.Grow(_male));
            genders.AddChild(Styles.Grow(_female));
            bodyRows.AddChild(genders);
            bodyRows.AddChild(Styles.Gap(8));

            var shapes = Styles.Column(6);
            create.AddChild(shapes);
            shapes.AddChild(FieldLabel("BUILD"));
            var frames = Styles.Row(8);
            shapes.AddChild(frames);
            foreach (char frame in "BCD")
            {
                var button = Toggle(BodyBuild.Preset(frame).Label.ToUpperInvariant(), () => _model.SetBuild(BodyBuild.Preset(frame)));
                _frames[frame - 'B'] = button;
                frames.AddChild(Styles.Grow(button));
            }
            _triangle = new BodyTriangle { Changed = b => _model.SetBuild(b) };
            shapes.AddChild(_triangle);
            bodyRows.AddChild(Styles.Gap(8));

            // HAIR: ◀  LONG  ▶ -- the toggles' buttons, the style between them.
            create.AddChild(FieldLabel("HAIR"));
            var hairs = Styles.Row(10);
            Button prev = Toggle("‹", () => onHairPrev?.Invoke());
            Button next = Toggle("›", () => onHairNext?.Invoke());
            prev.CustomMinimumSize = next.CustomMinimumSize = new Vector2(72, 56);
            Face(prev, false);
            Face(next, false);
            _hair = Styles.Display_("", 26, Styles.Cream);
            _hair.HorizontalAlignment = HorizontalAlignment.Center;
            _hair.VerticalAlignment = VerticalAlignment.Center;
            _hair.CustomMinimumSize = new Vector2(0, 56);
            hairs.AddChild(prev);
            hairs.AddChild(Styles.Grow(_hair));
            hairs.AddChild(next);
            create.AddChild(hairs);

            // SKIN and SUIT (Phase 21): HAIR's cycle with the colour itself
            // between the arrows, side by side so the form still fits 1080.
            create.AddChild(Styles.Gap(4));
            var colours = Styles.Row(24);
            create.AddChild(colours);
            (_skin, _skinSwatch) = Cycle(colours, "SKIN", onSkinPrev, onSkinNext);
            (_suit, _suitSwatch) = Cycle(colours, "SUIT", onSuitPrev, onSuitNext);

            create.AddChild(new Control { SizeFlagsVertical = Control.SizeFlags.ExpandFill, MouseFilter = Control.MouseFilterEnum.Ignore });
            // The button row: CREATE (SAVE in edit mode), then CANCEL and,
            // in edit mode, a small Danger DELETE on the far right.
            var formButtons = Styles.Column(14);
            _formButtons = formButtons;
            create.AddChild(formButtons);
            _createBtn = Primary("CREATE", 34, 84, () =>
            {
                if (_model?.Editing != null) _onSave?.Invoke();
                else _onCreate?.Invoke();
            });
            formButtons.AddChild(_createBtn);
            var cancelRow = Styles.Row(0);
            var cancel = Secondary("CANCEL", 16, 40, onCancel);
            cancel.CustomMinimumSize = new Vector2(180, 40);
            cancelRow.AddChild(cancel);
            cancelRow.AddChild(Styles.Grow(new Control { MouseFilter = Control.MouseFilterEnum.Ignore }));
            _deleteBtn = Small(Styles.Button("DELETE", true, onDelete));
            cancelRow.AddChild(_deleteBtn);
            formButtons.AddChild(Styles.Gap(4));
            formButtons.AddChild(cancelRow);

            // DELETE asks once, inline, in the button row's place.
            var confirm = Styles.Column(14);
            _confirm = confirm;
            create.AddChild(confirm);
            _confirmLine = Styles.Display_("", 24, Styles.Danger);
            _confirmLine.AutowrapMode = TextServer.AutowrapMode.WordSmart;
            confirm.AddChild(_confirmLine);
            var confirmRow = Styles.Row(10);
            var yes = Styles.Button("CONFIRM", true, onConfirmDelete);
            yes.AddThemeFontSizeOverride("font_size", 22);
            yes.CustomMinimumSize = new Vector2(0, 56);
            confirmRow.AddChild(Styles.Grow(yes));
            var keep = Secondary("KEEP", 22, 56, onKeep);
            confirmRow.AddChild(Styles.Grow(keep));
            confirm.AddChild(confirmRow);
            _createReason = Styles.Display_("", 22, Styles.Danger);
            _createReason.CustomMinimumSize = new Vector2(0, 32);
            create.AddChild(_createReason);

            // ---- Failed
            var failed = new CenterContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill, MouseFilter = Control.MouseFilterEnum.Ignore };
            var failCol = Styles.Column(24);
            failed.AddChild(failCol);
            _failReason = Styles.Display_("", 28, Styles.Danger);
            _failReason.HorizontalAlignment = HorizontalAlignment.Center;
            failCol.AddChild(_failReason);
            var retry = Primary("RETRY", 26, 64, onRetry);
            retry.CustomMinimumSize = new Vector2(260, 64);
            retry.SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter;
            failCol.AddChild(retry);
            _failed = failed;
            page.AddChild(failed);
        }

        public bool Visible => _root.Visible;

        public void Show(bool on) => _root.Visible = on;

        /// <summary>Draws the model; touches only what changed, so it can run every frame.</summary>
        public void Set(Characters model)
        {
            _model = model;
            Characters.State st = model.Now;
            bool entered = st != _lastState;
            _lastState = st;

            Txt(_heading, st == Characters.State.Create
                ? (model.Editing == null ? "CREATE CHARACTER" : "EDIT CHARACTER")
                : "CHARACTERS");
            Vis(_rotate, !string.IsNullOrEmpty(model.StageBody));
            Vis(_count, st == Characters.State.List);
            Vis(_loading, st == Characters.State.Loading);
            Vis(_list, st == Characters.State.List);
            Vis(_create, st == Characters.State.Create);
            Vis(_failed, st == Characters.State.Failed);

            switch (st)
            {
                case Characters.State.List:
                    Txt(_count, $"{model.Rows.Count} / {Characters.MaxCharacters}");
                    SetRows(model);
                    Dis(_new, !model.CanNew);
                    Dis(_edit, !model.CanPlay);
                    Dis(_play, !model.CanPlay);
                    Txt(_listNotice, model.Notice);
                    Vis(_listNotice, !string.IsNullOrEmpty(model.Notice));
                    break;
                case Characters.State.Create:
                    if (_name.Text != model.Name)
                    {
                        int caret = _name.CaretColumn;
                        _name.Text = model.Name;
                        _name.CaretColumn = Math.Min(caret, model.Name.Length);
                    }
                    if (entered) _name.CallDeferred(Control.MethodName.GrabFocus);
                    bool editing = model.Editing != null;
                    Vis(_bodyRows, !editing);
                    for (int i = 0; i < 3; i++)
                    {
                        Vis(_frames[i], model.Female == (i == 1));
                        Face(_frames[i], model.Build.Frame == 'B' + i);
                    }
                    _triangle.ShowBuild(model.Build, model.Female);
                    Vis(_formButtons, !model.Deleting);
                    Vis(_confirm, model.Deleting);
                    Vis(_deleteBtn, editing);
                    if (_createBtn.Text != (editing ? "SAVE" : "CREATE")) _createBtn.Text = editing ? "SAVE" : "CREATE";
                    if (model.Deleting) Txt(_confirmLine, $"DELETE {(model.Editing?.Name ?? "").ToUpperInvariant()}? THIS CANNOT BE UNDONE");
                    Face(_male, !model.Female);
                    Face(_female, model.Female);
                    Txt(_hair, Characters.HairLabel(model.Hair));
                    Txt(_skin, Characters.SwatchLabel("skin", model.Skin));
                    Txt(_suit, Characters.SwatchLabel("suit", model.Suit));
                    Swatch(_skinSwatch, Characters.SwatchColor("skin", model.Skin));
                    Swatch(_suitSwatch, Characters.SwatchColor("suit", model.Suit));
                    Dis(_createBtn, editing ? !model.CanSave : !model.CanCreate);
                    Txt(_createReason, model.Reason);
                    break;
                case Characters.State.Failed:
                    Txt(_failReason, model.Reason);
                    break;
            }
        }

        // ---- the rows ----------------------------------------------------

        private void SetRows(Characters model)
        {
            IReadOnlyList<CharacterRow> rows = model.Rows;
            var key = new StringBuilder();
            foreach (CharacterRow r in rows) key.Append(r.Token).Append('|').Append(r.Name).Append('|').Append(r.Body).Append('|').Append(r.Credits).Append('\n');
            string k = key.ToString();
            if (k != _rowsKey)
            {
                _rowsKey = k;
                foreach (var v in _rowViews) v.box.QueueFree();
                _rowViews.Clear();
                for (int i = 0; i < rows.Count; i++) _rowViews.Add(MakeRow(rows[i], i));
            }

            long now = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            for (int i = 0; i < _rowViews.Count; i++)
            {
                var (box, last, frame) = _rowViews[i];
                bool sel = i == model.Selected;
                Color border = box.HasFocus() ? Styles.Cream : sel ? Styles.Amber : Color.FromHtml("#33495B");
                int width = sel ? 2 : 1;
                if (frame.BorderColor != border || frame.BorderWidthTop != width)
                {
                    frame.BorderColor = border;
                    frame.SetBorderWidthAll(width);
                    frame.BorderWidthLeft = sel ? 7 : 1;
                    frame.BgColor = Color.FromHtml(sel ? "#23384B" : "#142435");
                }
                Txt(last, "Last played " + Characters.Relative(rows[i].LastSeenMs, now));
            }
        }

        private (PanelContainer, Label, StyleBoxFlat) MakeRow(CharacterRow row, int index)
        {
            var frame = new StyleBoxFlat
            {
                BgColor = Styles.Steel, BorderColor = Styles.Ink,
                ContentMarginLeft = 22, ContentMarginRight = 22, ContentMarginTop = 10, ContentMarginBottom = 10,
            };
            frame.SetBorderWidthAll(2);
            var box = new PanelContainer { FocusMode = Control.FocusModeEnum.All, MouseFilter = Control.MouseFilterEnum.Stop, MouseDefaultCursorShape = Control.CursorShape.PointingHand };
            box.AddThemeStyleboxOverride("panel", frame);
            box.GuiInput += e =>
            {
                if ((e is InputEventMouseButton mb && mb.Pressed && mb.ButtonIndex == MouseButton.Left)
                    || e.IsActionPressed("ui_accept"))
                {
                    box.AcceptEvent();
                    _onSelect?.Invoke(index);
                }
            };

            var line = Styles.Row(16);
            line.MouseFilter = Control.MouseFilterEnum.Ignore;
            box.AddChild(line);
            var slot = Styles.Display_($"{index + 1:00}", 22, Styles.Dust);
            slot.VerticalAlignment = VerticalAlignment.Center;
            slot.MouseFilter = Control.MouseFilterEnum.Ignore;
            line.AddChild(slot);
            var text = Styles.Column(2);
            text.MouseFilter = Control.MouseFilterEnum.Ignore;
            line.AddChild(Styles.Grow(text));
            var name = Styles.Display_(row.Name ?? "", 32, Styles.Cream);
            name.TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis;
            text.AddChild(name);
            var last = Styles.Display_("", 20, Styles.Dust);
            text.AddChild(last);

            var credits = Styles.Display_($"{row.Credits:N0} CR", 26, Styles.Amber);
            credits.HorizontalAlignment = HorizontalAlignment.Right;
            credits.VerticalAlignment = VerticalAlignment.Center;
            line.AddChild(credits);

            _rowsBox.AddChild(box);
            return (box, last, frame);
        }

        // ---- small helpers -----------------------------------------------

        private static void Vis(Control c, bool on) { if (c.Visible != on) c.Visible = on; }
        private static void Dis(BaseButton b, bool off) { if (b.Disabled != off) b.Disabled = off; }
        private static void Txt(Label l, string s) { s ??= ""; if (l.Text != s) l.Text = s; }

        /// <summary>
        /// A half-width colour cycle under `parent`: `SKIN  BROWN` over
        /// ◀ [swatch] ▶. Returns the name label and the swatch.
        /// </summary>
        private static (Label, ColorRect) Cycle(Control parent, string label, Action onPrev, Action onNext)
        {
            var col = Styles.Column(12);
            parent.AddChild(Styles.Grow(col));
            var head = Styles.Row(14);
            head.AddChild(FieldLabel(label));
            var name = Styles.Display_("", 20, Styles.Cream);
            name.TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis;
            head.AddChild(Styles.Grow(name));
            col.AddChild(head);
            var row = Styles.Row(10);
            Button prev = Toggle("‹", () => onPrev?.Invoke());
            Button next = Toggle("›", () => onNext?.Invoke());
            prev.CustomMinimumSize = next.CustomMinimumSize = new Vector2(72, 56);
            Face(prev, false);
            Face(next, false);
            // The swatch: the colour itself, framed so a dark suit still reads on slate.
            var frame = new PanelContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
            var border = new StyleBoxFlat { BgColor = Styles.Ink, BorderColor = Styles.Steel };
            border.SetBorderWidthAll(2);
            border.ContentMarginLeft = border.ContentMarginRight = border.ContentMarginTop = border.ContentMarginBottom = 3;
            frame.AddThemeStyleboxOverride("panel", border);
            var swatch = new ColorRect { CustomMinimumSize = new Vector2(0, 48), MouseFilter = Control.MouseFilterEnum.Ignore };
            frame.AddChild(swatch);
            row.AddChild(prev);
            row.AddChild(Styles.Grow(frame));
            row.AddChild(next);
            col.AddChild(row);
            return (name, swatch);
        }

        private static void Swatch(ColorRect r, Color? c)
        {
            bool known = c.HasValue;
            Color want = c ?? new Color(0, 0, 0, 0);
            if (r.Color != want) r.Color = want;
            if (r.GetParent() is Control f && f.Visible != known) f.Visible = known;
        }

        private static Label FieldLabel(string text)
        {
            var l = Styles.Display_(text, 20, Styles.Dust);
            Styles.LetterSpacing(l, 2);
            return l;
        }

        private static StyleBoxFlat Flat(Color bg, Color border, int width)
        {
            var sb = new StyleBoxFlat { BgColor = bg, BorderColor = border, ContentMarginLeft = 12, ContentMarginRight = 12, ContentMarginTop = 4, ContentMarginBottom = 4 };
            sb.SetBorderWidthAll(width);
            return sb;
        }

        /// <summary>The amber primary (PLAY, CREATE, RETRY), steel and dust when dark.</summary>
        private static Button Primary(string text, int size, int height, Action onPressed)
        {
            var b = Styles.Button(text, false, onPressed);
            b.AddThemeFontSizeOverride("font_size", size);
            b.CustomMinimumSize = new Vector2(0, height);
            b.AddThemeColorOverride("font_disabled_color", Styles.Dust);
            b.AddThemeStyleboxOverride("disabled", Flat(Styles.Steel, Styles.Ink, 3));
            return b;
        }

        /// <summary>The form's small Danger DELETE, CANCEL's size.</summary>
        private static Button Small(Button b)
        {
            b.AddThemeFontSizeOverride("font_size", 16);
            b.CustomMinimumSize = new Vector2(180, 40);
            return b;
        }

        /// <summary>A steel button with cream text (NEW CHARACTER, EDIT, SIGN OUT, CANCEL, KEEP).</summary>
        private static Button Secondary(string text, int size, int height, Action onPressed)
        {
            var b = Styles.Button(text, false, onPressed);
            b.AddThemeFontSizeOverride("font_size", size);
            b.CustomMinimumSize = new Vector2(0, height);
            foreach (string s in new[] { "font_color", "font_hover_color", "font_pressed_color", "font_focus_color" })
                b.AddThemeColorOverride(s, Styles.Cream);
            b.AddThemeColorOverride("font_disabled_color", new Color(Styles.Dust, 0.5f));
            foreach (var (state, tint) in new[] { ("normal", 1f), ("hover", 1.3f), ("pressed", 0.85f), ("focus", 1f) })
                b.AddThemeStyleboxOverride(state, Flat(new Color(Styles.Steel.R * tint, Styles.Steel.G * tint, Styles.Steel.B * tint), state == "focus" ? Styles.Amber : Color.FromHtml("#415265"), 2));
            b.AddThemeStyleboxOverride("disabled", Flat(Styles.Ink, Styles.Steel, 2));
            return b;
        }

        /// <summary>One half of a two-way toggle; Face() paints it on or off.</summary>
        private static Button Toggle(string text, Action onPressed)
        {
            var b = Styles.Button(text, false, onPressed);
            b.AddThemeFontSizeOverride("font_size", 24);
            b.FocusMode = Control.FocusModeEnum.All;
            b.SetMeta("on", -1);
            return b;
        }

        private static void Face(Button b, bool on)
        {
            int want = on ? 1 : 0;
            if ((int)b.GetMeta("on") == want) return;
            b.SetMeta("on", want);
            Color bg = on ? Styles.Amber : Styles.Steel;
            Color fg = on ? Styles.Ink : Styles.Cream;
            foreach (string s in new[] { "font_color", "font_hover_color", "font_pressed_color", "font_focus_color" })
                b.AddThemeColorOverride(s, fg);
            foreach (var (state, tint) in new[] { ("normal", 1f), ("hover", on ? 1.05f : 1.3f), ("pressed", 0.85f), ("focus", 1f) })
                b.AddThemeStyleboxOverride(state, Flat(new Color(bg.R * tint, bg.G * tint, bg.B * tint), state == "focus" ? Styles.Cream : Color.FromHtml("#415265"), 2));
        }
    }

    /// <summary>
    /// The select's 3D preview, in the main viewport, far below where the
    /// world will be: its own camera, an observation deck, a key spot and a
    /// faint fill, and the body on a turntable.
    /// </summary>
    public sealed class CharacterStage
    {
        // Camera-relative scenery stays behind the live, rotatable character.
        private void AddObservationDeck()
        {
            using var stream = typeof(CharacterStage).Assembly.GetManifestResourceStream("Sunward.Observatory.png");
            if (stream == null) return;
            byte[] bytes = new byte[stream.Length];
            stream.ReadExactly(bytes);
            using var image = new Image();
            if (image.LoadPngFromBuffer(bytes) != Error.Ok) return;
            var material = new ShaderMaterial
            {
                Shader = Look.Shader("""
                    shader_type spatial;
                    render_mode unshaded, fog_disabled, cull_disabled;
                    uniform sampler2D deck : source_color, filter_linear;
                    uniform float split;
                    void fragment() {
                        vec2 uv = vec2((SCREEN_UV.x - split) / (1.0 - split), SCREEN_UV.y);
                        float ratio = VIEWPORT_SIZE.x * (1.0 - split) / VIEWPORT_SIZE.y / 1.77778;
                        vec2 crop = vec2(min(ratio, 1.0), min(1.0 / ratio, 1.0));
                        vec2 coord = (uv - 0.5) * crop + 0.5;
                        ALBEDO = texture(deck, coord).rgb * (0.88 - 0.7 * distance(uv, vec2(0.5)));
                    }
                    """)
            };
            material.SetShaderParameter("deck", ImageTexture.CreateFromImage(image));
            material.SetShaderParameter("split", CharactersView.ListShare);
            _camera.AddChild(new MeshInstance3D
            {
                Name = "ObservationDeck", Position = new Vector3(0, 0, -20),
                Mesh = new QuadMesh { Size = new Vector2(100, 100) },
                MaterialOverride = material, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off
            });
        }

        /// <summary>Far below any world, so nothing of one ever shares the frame.</summary>
        private static readonly Vector3 Origin = new Vector3(0, -5000f, 0);
        private const float DragRadPerPx = 0.012f;   // a full turn is ~520 px of drag
        private const float EyeDistance = 5.1f, EyeHeight = 1.48f, LookHeight = 0.95f;
        private const float FovDeg = 30f;

        private readonly AssetRegistry _assets;
        private readonly Node3D _root, _turntable, _deckGuide;
        private readonly Camera3D _camera;
        private Node3D _body;
        private Viewport.Msaa? _previousMsaa;
        private Skeleton3D _skeleton;
        private int _head = -1;
        private string _bodyId, _hairId, _skinId, _suitId;
        private int _generation;
        // The hair, worn exactly as a body in the world wears it (EntityViews.Dress).
        private readonly Dictionary<string, string> _worn = new(), _wornDrawn = new();
        private readonly Dictionary<string, Node3D> _wornNodes = new();

        public CharacterStage(Node parent, AssetRegistry assets)
        {
            _assets = assets;
            _root = new Node3D { Name = "CharacterStage", Position = Origin };
            parent.AddChild(_root);

            // The camera's own environment: a dark fallback and a low
            // ambient, whatever the world's WorldEnvironment says.
            var env = new Godot.Environment
            {
                BackgroundMode = Godot.Environment.BGMode.Color,
                BackgroundColor = Color.FromHtml("#0B0E14"),
                AmbientLightSource = Godot.Environment.AmbientSource.Color,
                AmbientLightColor = new Color(0.30f, 0.32f, 0.40f),
                AmbientLightEnergy = 0.6f,
            };
            _camera = new Camera3D { Name = "StageEye", Fov = FovDeg, Near = 0.5f, Far = 60f, Environment = env };
            _root.AddChild(_camera);
            Zoom(0f);

            AddObservationDeck();

            // The key light is a spot, not a DirectionalLight3D: under
            // gl_compatibility a second directional (the world's sun is the
            // first) lights nothing. Overhead, front-left, warm.
            var key = new SpotLight3D
            {
                Name = "Key", LightEnergy = 1.7f, SpotRange = 14f, SpotAngle = 24f, SpotAttenuation = 0.6f,
                LightColor = new Color(1f, 0.93f, 0.82f), ShadowEnabled = false,
            };
            key.Transform = new Transform3D(Basis.Identity, new Vector3(-2.2f, 5.2f, 3.0f))
                .LookingAt(new Vector3(0, 0.9f, 0), Vector3.Up);
            _root.AddChild(key);
            // A faint cool fill from the other side, and a rim from behind.
            var fill = new OmniLight3D { Name = "Fill", LightEnergy = 1.7f, OmniRange = 8f, LightColor = new Color(0.55f, 0.7f, 1f) };
            _root.AddChild(fill);
            fill.Position = new Vector3(1.6f, 1.68f, 2.4f);
            var rim = new OmniLight3D { Name = "Rim", LightEnergy = 1.35f, OmniRange = 6f, LightColor = Styles.Amber };
            _root.AddChild(rim);
            rim.Position = new Vector3(0.6f, 2.2f, -2.2f);

            // A soft contact shadow and inset deck guide follow the stage perspective.
            var guide = new ShaderMaterial
            {
                Shader = Look.Shader("""
                    shader_type spatial;
                    render_mode unshaded, cull_disabled, fog_disabled;
                    uniform vec3 accent : source_color;
                    void fragment() {
                        float r = length(UV - 0.5) * 2.0;
                        float aa = fwidth(r);
                        float line = 1.0 - smoothstep(0.003, 0.003 + aa, abs(r - 0.75));
                        float shadow = 0.80 * (1.0 - smoothstep(0.12, 0.82, r));
                        ALBEDO = mix(vec3(0.004, 0.012, 0.02), accent, line);
                        ALPHA = max(shadow, line * 0.78);
                    }
                    """)
            };
            guide.SetShaderParameter("accent", Look.Value(Styles.Amber));
            _deckGuide = new MeshInstance3D
            {
                Name = "DeckGuide", Mesh = new PlaneMesh { Size = new Vector2(1.9f, 1.9f) },
                MaterialOverride = guide, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off
            };
            _root.AddChild(_deckGuide);

            _turntable = new Node3D { Name = "Turntable" };
            _root.AddChild(_turntable);
            _root.Visible = false;
        }

        /// <summary>
        /// Shows the stage with `bodyId` on it (null = empty) wearing `hairId`
        /// (null or hair.none = bald) and takes the camera.
        /// </summary>
        public void Show(string bodyId, string hairId, string skinId = null, string suitId = null)
        {
            // Thin silhouette geometry needs subpixel coverage in the portrait.
            // The stage shares the main viewport, so preserve gameplay settings.
            if (_previousMsaa == null)
            {
                Viewport viewport = _camera.GetViewport();
                _previousMsaa = viewport.Msaa3D;
                if (viewport.Msaa3D < Viewport.Msaa.Msaa4X) viewport.Msaa3D = Viewport.Msaa.Msaa4X;
            }
            _root.Visible = true;
            _deckGuide.Visible = !string.IsNullOrEmpty(bodyId);
            if (!_camera.Current) _camera.Current = true;
            if (hairId != _hairId || skinId != _skinId || suitId != _suitId)
            {
                _hairId = hairId;
                _skinId = skinId;
                _suitId = suitId;
                _worn["hair"] = hairId ?? "";
                _worn["skin"] = skinId ?? "";   // Phase 21: Dress tints these two
                _worn["suit"] = suitId ?? "";
                Dress();   // the body stays; only the piece is swapped
            }
            if (bodyId == _bodyId) return;   // an unknown or failed id is tried once, not every frame
            _bodyId = bodyId;
            _head = -1;
            _body?.QueueFree();
            _body = null;
            _wornDrawn.Clear();   // the pieces went with the body
            _wornNodes.Clear();
            _turntable.Rotation = Vector3.Zero;   // a new body faces the camera
            if (string.IsNullOrEmpty(bodyId)) return;
            int gen = ++_generation;
            _assets.Attach(bodyId, _turntable, holder =>
            {
                if (gen != _generation) { holder.QueueFree(); return; }
                _body = holder;
                foreach (var skeleton in AssetRegistry.Descendants<Skeleton3D>(holder))
                {
                    _skeleton = skeleton;
                    _head = EntityViews.Bone(skeleton, "head");
                    if (_head >= 0) break;
                }
                Idle(holder);
                Dress();
            });
        }

        /// <summary>The `hair` slot on the body: `hair.<style>@<body>` when built, the bare piece otherwise.</summary>
        private void Dress()
        {
            if (_body != null) EntityViews.Dress(_assets, a => a, _body, _worn, _wornDrawn, _wornNodes);
        }

        private static void Idle(Node model)
        {
            foreach (AnimationPlayer ap in AssetRegistry.Descendants<AnimationPlayer>(model))
            {
                if (!ap.HasAnimation("idle")) continue;
                CharacterAnim.Mix(ap);
                ap.GetAnimation("idle").LoopMode = Animation.LoopModeEnum.Linear;
                ap.Play("idle");
                return;
            }
        }

        /// <summary>Drag across the stage turns the body: dx in pixels, left drag turns it left.</summary>
        public void Drag(float dx) => _turntable.RotateY(-dx * DragRadPerPx);

        private float _zoom;
        public void Zoom(float delta)
        {
            _zoom = Mathf.Clamp(_zoom + delta, 0f, 1f);
            _camera.Fov = Mathf.Lerp(FovDeg, 5f, _zoom);
            _camera.Transform = new Transform3D(Basis.Identity, new Vector3(0, Mathf.Lerp(EyeHeight, 1.67f, _zoom), EyeDistance))
                .LookingAt(new Vector3(0, Mathf.Lerp(LookHeight, 1.635f, _zoom), 0), Vector3.Up);
        }

        /// <summary>The camera kept so the body sits mid-stage at any aspect. The body only turns when dragged.</summary>
        public void Frame(double dt)
        {
            if (!_root.Visible) return;
            Viewport vp = _camera.GetViewport();
            if (vp == null) return;
            Vector2 size = vp.GetVisibleRect().Size;
            if (size.Y <= 0) return;
            // Shift the image so the body stands at the centre of the right
            // (1 − ListShare) of the screen: half of that share right of centre.
            float visibleW = 2f * EyeDistance * Mathf.Tan(Mathf.DegToRad(_camera.Fov / 2f)) * (size.X / size.Y);
            float shift = (CharactersView.ListShare / 2f) * visibleW;
            // The idle leans forward. At portrait scale a profile would
            // move off the turntable centre by nearly half the viewport.
            float offset = 0;
            if (_zoom > 0 && _head >= 0)
                offset = _root.ToLocal(_skeleton.ToGlobal(_skeleton.GetBoneGlobalPose(_head).Origin)).X;
            _camera.HOffset = -shift + _zoom * offset;
        }

        public void Free()
        {
            _generation++;
            if (_previousMsaa is Viewport.Msaa previous && GodotObject.IsInstanceValid(_camera) && _camera.IsInsideTree())
                _camera.GetViewport().Msaa3D = previous;
            _previousMsaa = null;
            if (GodotObject.IsInstanceValid(_root)) _root.QueueFree();
            _body = null;
            _bodyId = _hairId = _skinId = _suitId = null;
            _wornDrawn.Clear();
            _wornNodes.Clear();
        }
    }
}
