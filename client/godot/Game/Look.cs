// One look on two renderers (#359).
//
// Godot's Compatibility renderer adds up light in DISPLAY values: a shader that
// writes ALBEDO = vec3(.2) shows .2. Forward+ works in linear light and converts
// at the end, so the same .2 shows as .48, pale. Every shader here is written in
// display values, so for Forward+ each result is converted once, at the end.
// Measured with grey patches: after that the two agree to 2/255 above near-black.

using System;
using System.Text.RegularExpressions;
using Godot;

namespace SpaceAdventure.Game
{
    internal static class Look
    {
        /// <summary>False where Godot fell back to Compatibility (no Vulkan or Direct3D 12).</summary>
        public static readonly bool Forward = RenderingServer.GetCurrentRenderingMethod() != "gl_compatibility";

        /// <summary>
        /// Call once a sun has its energy and colour. Compatibility adds it to the ambient light in
        /// display values, which comes out brighter and less tinted. Both numbers were fitted to lit
        /// ground at Haven Port, Breakwater and Kiln Yard.
        /// </summary>
        public static void Sun(DirectionalLight3D sun)
        {
            if (!Forward) return;
            sun.LightEnergy *= 2.4f;
            sun.LightColor = sun.LightColor.Lerp(Colors.White, .6f);
        }

        /// <summary>A colour for a uniform of such a shader. Forward+ converts every Color it is handed, hint or not, but never a Vector4.</summary>
        public static Vector4 Value(Color c) => new Vector4(c.R, c.G, c.B, c.A);

        /// <summary>
        /// A shader whose colours, uniforms and textures included, are display values.
        /// One that only multiplies `source_color` textures and colours needs no help: both renderers agree on it already.
        /// </summary>
        public static Shader Shader(string code) => new Shader { Code = Forward ? Linear(code) : code };

        internal static string Linear(string code)
        {
            // Colours stay display values until the end, so nothing converts them on the way in.
            code = Regex.Replace(code, @":\s*source_color\s*,", ":");
            code = Regex.Replace(code, @":\s*source_color\b", "");
            foreach (string stage in new[] { "void fragment", "void sky" })
            {
                int at = code.IndexOf(stage, StringComparison.Ordinal);
                if (at < 0) continue;
                int end = code.IndexOf('{', at);
                for (int depth = 1; depth > 0;) { char c = code[++end]; depth += c == '{' ? 1 : c == '}' ? -1 : 0; }
                string tail = "";
                foreach (string name in stage == "void sky" ? new[] { "COLOR" } : new[] { "ALBEDO", "EMISSION" })
                    if (Regex.IsMatch(code[at..end], $@"\b{name}\b"))
                        tail += $"{name}=mix(pow((max({name},vec3(0.))+.055)/1.055,vec3(2.4)),{name}/12.92,lessThan({name},vec3(.04045)));\n";
                code = code.Insert(end, tail);
            }
            return code;
        }
    }
}
