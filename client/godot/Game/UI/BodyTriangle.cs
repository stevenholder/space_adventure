using Godot;
using System;

namespace SpaceAdventure.Game.UI
{
    public partial class BodyTriangle : Control
    {
        public Action<BodyBuild> Changed;
        BodyBuild current;
        bool legacy, dragging;
        readonly string[] ends;
        readonly bool soon;   // drawn, but not in the game yet
        /// <summary>The corners' names: left, top, right. <paramref name="soon"/>: greyed, takes no mouse.</summary>
        public BodyTriangle(string left = "LEAN", string top = "MUSCULAR", string right = "HEAVY", bool soon = false)
        {
            ends = new[] { left, top, right };
            this.soon = soon;
            CustomMinimumSize = new Vector2(260, 188);
            if (soon) { MouseFilter = MouseFilterEnum.Ignore; Modulate = new Color(1, 1, 1, .4f); current = BodyBuild.Balanced(false); }
            else MouseDefaultCursorShape = CursorShape.Cross;
        }
        public void ShowBuild(BodyBuild b, bool female)
        {
            bool original = b == default;
            if (original) b = BodyBuild.Balanced(female);
            if (current == b && legacy == original) return;
            current = b;
            legacy = original;
            QueueRedraw();
        }
        float Width => Math.Min(Size.X - 46, 310);
        public override void _GuiInput(InputEvent e)
        {
            if (e is InputEventMouseButton b && b.ButtonIndex == MouseButton.Left) dragging = b.Pressed;
            if (!dragging || e is not InputEventMouse mouse) return;
            int m = Math.Clamp(Mathf.RoundToInt((146 - mouse.Position.Y) * 100 / 116), 0, 100);
            int h = Math.Clamp(Mathf.RoundToInt((mouse.Position.X - Size.X/2) * 100 / Width + (100-m)*.5f), 0, 100-m);
            Changed?.Invoke(new BodyBuild(current.Frame, m, h));
            AcceptEvent();
        }
        public override void _Draw()
        {
            if (current == default) return;
            float x = Size.X / 2;
            Vector2 l = new(x - Width/2, 146), m = new(x, 30), h = new(x + Width/2, 146);
            DrawPolygon(new[] { l, m, h }, soon ? new[] { Styles.Steel, Styles.Steel, Styles.Steel } : new[] { new Color("386177"), new Color("986e45"), new Color("495069") });
            DrawPolyline(new[] { l, m, h, l }, Styles.Cream, 1.5f, true);
            for (int i = 1; i < 4; i++)
            {
                float f = i/4f;
                var grid = new Color(Styles.Cream, .24f);
                DrawLine(l.Lerp(m,f), h.Lerp(m,f), grid);
                DrawLine(m.Lerp(l,f), h.Lerp(l,f), grid);
                DrawLine(m.Lerp(h,f), l.Lerp(h,f), grid);
            }
            if (!legacy)
            {
                Vector2 p = (current.Lean*l + current.Muscle*m + current.Heavy*h)/100;
                DrawCircle(p, 10, Styles.Ink);
                DrawCircle(p, 7, soon ? Styles.Dust : Styles.Amber);
            }
            void Label(string text, float cx, float y) => DrawString(ThemeDB.FallbackFont,
                new Vector2(cx-66,y), text, HorizontalAlignment.Center, 132, 15, Styles.Cream);
            string End(int i, int part) => legacy || soon ? ends[i] : $"{ends[i]} {part}%";
            Label(End(1, current.Muscle), x, 18);
            Label(End(0, current.Lean), l.X+34, 175);
            Label(End(2, current.Heavy), h.X-34, 175);
        }
    }
}
