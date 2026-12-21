// Phase 32 the gunsmith's SWAP (#155): strip what is in a slot, then fit the
// picked replacement. Two cmds, two replies, and the player can do anything
// between them (switch guns, close the panel, load ammo), so the second step
// is driven only by what was recorded when the first was sent: the strip's
// seq, the weapon's uid, the slot and the replacement's uid. A reply is
// matched by its echoed seq and opcode (PROTOCOL "cmd / cmd_result": every
// cmd gets exactly one cmd_result echoing both); any other reply -- an ammo
// load, another mod -- leaves the swap where it is. Engine-free so the
// headless self-test drives it reply by reply.

namespace SpaceAdventure.Game
{
    public sealed class GunsmithSwap
    {
        public enum Step { Idle, Stripping, Fitting }

        /// <summary>What a reply did to the swap.</summary>
        public enum Outcome
        {
            /// <summary>Not this swap's reply (another seq or opcode, or no swap): nothing changed.</summary>
            Unrelated,
            /// <summary>The strip went through: send the fit for (Weapon, Slot, Replacement), then call Fitting(seq).</summary>
            FitNext,
            /// <summary>The strip was refused: nothing changed on the gun, the swap is over.</summary>
            StripRefused,
            /// <summary>The fit went through: the swap is done.</summary>
            Swapped,
            /// <summary>The fit was refused: the old part is off (in the bag), the new one is not fitted.</summary>
            FitRefused,
        }

        public Step State { get; private set; } = Step.Idle;
        public ushort Seq { get; private set; }
        public ushort Opcode { get; private set; }
        public long Weapon { get; private set; }
        public string Slot { get; private set; } = "";
        public long Replacement { get; private set; }

        public bool Pending => State != Step.Idle;

        /// <summary>The strip cmd `seq` (opcode `op`) was sent for weapon / slot, to fit `replacement` after. False while a swap is pending.</summary>
        public bool Begin(ushort seq, ushort op, long weapon, string slot, long replacement)
        {
            if (Pending || weapon == 0 || string.IsNullOrEmpty(slot) || replacement == 0) return false;
            State = Step.Stripping;
            Seq = seq;
            Opcode = op;
            Weapon = weapon;
            Slot = slot;
            Replacement = replacement;
            return true;
        }

        /// <summary>A cmd_result. Only the matching seq + opcode moves the swap.</summary>
        public Outcome OnReply(ushort seq, ushort op, bool ok)
        {
            if (!Pending || seq != Seq || op != Opcode) return Outcome.Unrelated;
            if (State == Step.Stripping)
            {
                if (ok) return Outcome.FitNext; // the caller sends the fit and calls Fitting, or Clear when it cannot
                Clear();
                return Outcome.StripRefused;
            }
            Clear();
            return ok ? Outcome.Swapped : Outcome.FitRefused;
        }

        /// <summary>After FitNext: the fit cmd `seq` was sent for the recorded weapon, slot and replacement.</summary>
        public void Fitting(ushort seq)
        {
            if (State != Step.Stripping) return;
            State = Step.Fitting;
            Seq = seq;
        }

        /// <summary>After FitNext, when the fit cannot be sent (the gun or the part left the bag), or on a lost connection: forget the swap.</summary>
        public void Clear()
        {
            State = Step.Idle;
            Seq = 0;
            Weapon = 0;
            Slot = "";
            Replacement = 0;
        }
    }
}
