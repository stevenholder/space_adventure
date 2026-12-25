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
        internal HavenStop? Pin => _atlas.Pin;
        internal string ChosenBody => _atlas.ChosenBody;
        internal void PressBody(string id) => _atlas.PressBody(id);
        internal void ResetGuide() { _atlas.Reset(); Close(); }
        internal void TogglePin(HavenStop stop) => _atlas.TogglePin(stop);
        internal void PressStop(string name) => _atlas.SelectStop(name);
        internal void Garage(List<(string name, string where)> ours) => _atlas.Garage = ours;
        internal void Guide(IEnumerable<HavenStop> stops, Vector3 player, float radius, List<PlaceDef> system, Vector3 far, PlaceDef on, Structures city)
        {
            if (!_atlas.Visible) _atlas.Opened(system, player.Length() > radius + 1350);
            _atlas.Visible = true;
            (_atlas.Streets, _atlas.Buildings) = (city.Streets, city.Buildings);
            _atlas.UpdateStops(stops, player, radius, far, on);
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

        public void Close() => Open = _atlas.Visible = false;

        /// <summary>Updates the map. Called every frame, after Guide; does nothing while closed.</summary>
        public void Draw(TerrainField terrain, Vector3 playerFacing, IEnumerable<MapMarker> markers)
        {
            if (_atlas.Visible && terrain != null) _atlas.Refresh(terrain, playerFacing, markers);
        }
    }
}
