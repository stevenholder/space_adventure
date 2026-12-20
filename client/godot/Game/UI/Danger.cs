// Loop polish 2 (2026-12-20): the contested POIs say plainly what they are.
// A zone's `danger` text (zones/*.json, served in the defs `security` rows)
// shows as a red banner under the compass while the player stands within
// its `danger_radius` metres of arc -- the camp reads "not a starter's
// fight" before its first shot. Pure rules + one label; Boot feeds it from
// FirstStepsFrame.

using System;
using System.Collections.Generic;
using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game.UI
{
    public static class DangerRules
    {
        /// <summary>The nearest zone's warning among (text, radius, arc to it); "" when outside every radius.</summary>
        public static string Pick(IEnumerable<(string text, double radius, double arc)> zones)
        {
            string best = "";
            double bestArc = double.MaxValue;
            foreach (var (text, radius, arc) in zones)
                if (!string.IsNullOrEmpty(text) && radius > 0 && arc <= radius && arc < bestArc) { best = text; bestArc = arc; }
            return best;
        }

        /// <summary>The warning at sim point (x, y, z), from the defs' security rows.</summary>
        public static string At(Defs defs, double x, double y, double z)
        {
            if (defs?.Security == null) return "";
            double len = Math.Sqrt(x * x + y * y + z * z);
            if (len < 1e-9) return "";
            double r = defs.Planet != null && defs.Planet.Radius > 0 ? defs.Planet.Radius : len;
            var rows = new List<(string, double, double)>();
            foreach (SecurityDef s in defs.Security)
            {
                if (s?.Dir == null || s.Dir.Length < 3 || string.IsNullOrEmpty(s.Danger)) continue;
                double dl = Math.Sqrt(s.Dir[0] * s.Dir[0] + s.Dir[1] * s.Dir[1] + s.Dir[2] * s.Dir[2]);
                if (dl < 1e-9) continue;
                double cos = (x * s.Dir[0] + y * s.Dir[1] + z * s.Dir[2]) / (len * dl);
                rows.Add((s.Danger, s.DangerRadius, r * Math.Acos(Math.Max(-1.0, Math.Min(1.0, cos)))));
            }
            return Pick(rows);
        }
    }

    /// <summary>The banner: red, centred under the compass, brighter for 3 s after you cross in.</summary>
    public sealed class DangerBanner
    {
        private readonly Label _label;
        private string _shown = "";
        private double _since;

        public DangerBanner(Control root)
        {
            _label = Styles.Display_("", 17, Styles.Danger);
            _label.HorizontalAlignment = HorizontalAlignment.Center;
            _label.AutowrapMode = TextServer.AutowrapMode.WordSmart;
            _label.MouseFilter = Control.MouseFilterEnum.Ignore;
            Styles.Pin(_label, Control.LayoutPreset.CenterTop, 0, 196, 980);
            _label.Visible = false;
            root.AddChild(_label);
        }

        /// <summary>What it reads now (the playtest log reads it).</summary>
        public string Text => _label.Visible ? _label.Text : "";

        public void Set(string text, bool hide, double now)
        {
            if (text != _shown) { _shown = text; _since = now; }
            _label.Visible = !hide && text != "";
            if (!_label.Visible) return;
            _label.Text = text;
            float k = now - _since < 3 ? 1f : 0.75f;
            _label.Modulate = new Color(1, 1, 1, k);
        }
    }
}
