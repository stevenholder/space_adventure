// The map (M): opens and closes HavenAtlas, which draws it.

using System.Collections.Generic;
using Godot;
using SpaceAdventure.Net;
using SpaceAdventure.Sim;

namespace SpaceAdventure.Game
{
    public sealed class MapView
    {
        private readonly HavenAtlas _atlas = new() { Visible = false, ZIndex = 80 };
        /// <summary>The map of a planet with a supply war, instead of the atlas's sheets of it. Boot.War.cs makes it.</summary>
        internal FrontierMap War
        {
            get => _war;
            set
            {
                _war = value;
                _atlas.Planet = value == null ? null : () => _sky = false;
                if (value == null) return;
                value.Exit = Close;
                value.ToSystem = () => { _sky = true; _atlas.PressBody(null); };
            }
        }
        private FrontierMap _war;
        private bool _sky; // the system's sheet, from the frontier's map
        internal HavenStop? Pin => _atlas.Pin;
        internal string ChosenBody => _atlas.ChosenBody;
        internal void PressBody(string id) => _atlas.PressBody(id);
        internal void ResetGuide() { _atlas.Reset(); Close(); }
        internal void TogglePin(HavenStop stop) => _atlas.TogglePin(stop);
        internal void PressStop(string name) => _atlas.SelectStop(name);
        internal void Garage(List<(string name, string where)> ours)
        {
            _atlas.Garage = ours;
            if (War != null) War.Garage = ours;
        }
        internal void Guide(IEnumerable<HavenStop> stops, Vector3 player, float radius, List<PlaceDef> system, Vector3 far_, PlaceDef on, Structures city)
        {
            if (War != null)
            {
                bool far = player.Length() > radius + 1350;
                if (!War.Visible && !_atlas.Visible) { War.Opened(); _sky = far; _atlas.Opened(system, true); }
                (War.Visible, _atlas.Visible) = (!_sky, _sky);
                _atlas.UpdateStops(stops, player, radius, far_, on);
                return;
            }
            if (!_atlas.Visible) _atlas.Opened(system, player.Length() > radius + 1350);
            _atlas.Visible = true;
            (_atlas.Streets, _atlas.Buildings) = (city.Streets, city.Buildings);
            _atlas.UpdateStops(stops, player, radius, far_, on);
        }

        public MapView(Control root)
        {
            root.AddChild(_atlas);
            _atlas.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.FullRect);
            _atlas.Exit = Close;
        }

        public bool Open { get; private set; }

        public void Toggle()
        {
            if (Open) Close();
            else Open = true;
        }

        public void Close()
        {
            Open = _atlas.Visible = false;
            if (War != null) War.Visible = false;
        }

        /// <summary>Updates the map. Called every frame, after Guide; does nothing while closed.</summary>
        public void Draw(TerrainField terrain, Vector3 playerFacing, IEnumerable<MapMarker> markers, Vec3 me)
        {
            if (Open && War?.Visible == true)
            {
                War.Pinned = Pin?.Name ?? "";
                War.Refresh(me, Frame.ToSim(playerFacing), markers);
            }
            if (_atlas.Visible && terrain != null) _atlas.Refresh(terrain, playerFacing, markers);
        }
    }
}
