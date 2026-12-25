// The gestures everybody can see (docs/MOVES.md "Emotes"): a click or its number sends one.
using System;
using Godot;

namespace SpaceAdventure.Game.UI;

public sealed class EmoteView : ModalView
{
    public static readonly (string Id, string Name)[] All =
    {
        ("dance", "Dance"), ("yes", "Yes"), ("no", "No"), ("fold_arms", "Fold arms"), ("talk", "Talk"), ("phone", "On the phone"),
    };

    private readonly Action<string> _send;

    public EmoteView(Control root, Action<string> send) : base(root, "Gestures", 420, category: "F I E L D    /    G E S T U R E S") => _send = send;

    /// <summary>The gesture on number key `n` (1 is the first), or null.</summary>
    public static string On(int n) => n >= 1 && n <= All.Length ? All[n - 1].Id : null;

    protected override void Fill(VBoxContainer body)
    {
        for (int i = 0; i < All.Length; i++)
        {
            string id = All[i].Id;
            body.AddChild(FrontierPanel.Button($"{i + 1}    {All[i].Name}", false, () => _send(id)));
        }
        body.AddChild(FrontierPanel.Label("Walk, or do anything else, to stop.", 16, Styles.Dust));
    }
}
