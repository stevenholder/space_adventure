using Godot;
using System;
using System.Collections.Generic;
using System.IO;

namespace SpaceAdventure.Game
{
    // The original GLB remains shared with NPCs. Each playable preset has
    // a skin map in UV2. Eyes and brows use separate UV0 materials.
    internal static class ColonistSkin
    {
        private static readonly Dictionary<char, Texture2D> Maps = new();
        private static readonly Dictionary<(char, string), StandardMaterial3D> Materials = new();

        private static Texture2D Map(char frame)
        {
            if (Maps.TryGetValue(frame, out var map)) return map;
            return Maps[frame] = LoadMap("Colonist.skin." + frame);
        }

        internal static Texture2D LoadMap(string resource)
        {
            using var stream = typeof(ColonistSkin).Assembly.GetManifestResourceStream(resource)
                ?? throw new InvalidDataException($"Missing texture {resource}");
            var bytes = new byte[stream.Length];
            stream.ReadExactly(bytes);
            using var image = new Image();
            if (image.LoadPngFromBuffer(bytes) != Error.Ok || image.GenerateMipmaps() != Error.Ok)
                throw new InvalidDataException($"Invalid texture {resource}");
            return ImageTexture.CreateFromImage(image);
        }

        public static StandardMaterial3D MaterialFor(char frame, string name)
        {
            if (Materials.TryGetValue((frame, name), out var material)) return material;
            // Keep the ordinary albedo factor free for the eight palette
            // swatches. Godot exposes UV2 on its secondary colour layer.
            return Materials[(frame, name)] = new StandardMaterial3D
            {
                ResourceName = name,
                AlbedoColor = Colors.White,
                Roughness = .74f,
                TextureFilter = BaseMaterial3D.TextureFilterEnum.LinearWithMipmapsAnisotropic,
                DetailEnabled = true,
                DetailUVLayer = BaseMaterial3D.DetailUV.UV2,
                DetailBlendMode = BaseMaterial3D.BlendModeEnum.Mul,
                DetailAlbedo = Map(frame)
            };
        }

        // The first-person and camera-cut shaders both bypass StandardMaterial3D.
        public static void BindAlbedo(ShaderMaterial shader, BaseMaterial3D source)
        {
            if (source.DetailEnabled && source.DetailUVLayer == BaseMaterial3D.DetailUV.UV2
                && source.DetailAlbedo != null && Maps.ContainsValue(source.DetailAlbedo))
            {
                shader.SetShaderParameter("skin_uv2", true);
                shader.SetShaderParameter("albedo_tex", source.DetailAlbedo);
            }
            else if (source.AlbedoTexture != null)
                shader.SetShaderParameter("albedo_tex", source.AlbedoTexture);
        }
    }
}
