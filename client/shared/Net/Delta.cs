// `snapshot_delta` (docs/PROTOCOL.md "Snapshots that carry only what
// changed"): the client's own exact rows, then the packed rows that changed
// since the tick before. SnapshotTable puts the whole snapshot together
// again, so nothing else in the game knows the difference.

using System;
using System.Collections.Generic;

namespace SpaceAdventure.Net
{
    public sealed class SnapshotTable
    {
        private const byte Pos = 1, Rot = 2, Vel = 4, Seat = 8, Health = 16, Flags = 32, Pitch = 64, Wide = 128;
        private const float PosStep = 1f / 512, VelStep = 1f / 64;
        private const double QuatScale = 1.4142135623730951 * QuatLimit;
        private const int QuatLimit = (1 << 14) - 1;

        private readonly Dictionary<uint, int> _at = new Dictionary<uint, int>();
        private readonly List<EntityRow> _rows = new List<EntityRow>();
        private uint _tick;
        private bool _on; // a full one has come

        /// <summary>
        /// Reads one frame. False: it builds on a snapshot we do not have, and
        /// there is nothing to show until the next full one (at most 5 s).
        /// Our own rows come first in <paramref name="snap"/>.
        /// </summary>
        public bool Apply(WireReader r, out Snapshot snap)
        {
            snap = new Snapshot { Tick = r.ReadU32("snapshot tick"), AckSeq = r.ReadU16("snapshot ack_seq") };
            byte kind = r.ReadU8("snapshot kind");
            if (kind > 1) throw new WireException($"snapshot_delta: kind {kind}");
            var own = new EntityRow[r.ReadU8("snapshot own count")];
            for (int i = 0; i < own.Length; i++) own[i] = Decode.EntityRow(ref r);
            if (kind == 1)
            {
                _rows.Clear();
                _at.Clear();
            }
            else if (!_on || snap.Tick != _tick + 1)
            {
                _on = false;
                return false;
            }
            _on = false; // until all of it is read
            for (int n = r.ReadU16("snapshot gone count"); n > 0; n--) Remove(ReadId(ref r));
            for (int n = r.ReadU16("snapshot row count"); n > 0; n--) ReadRow(ref r);
            r.ExpectEnd("snapshot_delta");
            _on = true;
            _tick = snap.Tick;

            var all = new List<EntityRow>(own.Length + _rows.Count);
            all.AddRange(own);
            foreach (var row in _rows)
            {
                bool ours = false;
                foreach (var o in own) ours |= o.Id == row.Id;
                if (!ours) all.Add(row);
            }
            snap.Entities = all.ToArray();
            return true;
        }

        private void Remove(uint id)
        {
            if (!_at.TryGetValue(id, out int i)) return;
            int last = _rows.Count - 1;
            _rows[i] = _rows[last];
            _at[_rows[i].Id] = i;
            _rows.RemoveAt(last);
            _at.Remove(id);
        }

        private void ReadRow(ref WireReader r)
        {
            uint id = ReadId(ref r);
            byte mask = r.ReadU8("row mask");
            if (!_at.TryGetValue(id, out int at))
            {
                at = _rows.Count;
                _at[id] = at;
                _rows.Add(new EntityRow { Id = id });
            }
            var e = _rows[at];
            bool wide = (mask & Wide) != 0;
            if ((mask & Pos) != 0)
            {
                e.PosX = wide ? r.ReadF32("pos.x") : ReadI24(ref r) * PosStep;
                e.PosY = wide ? r.ReadF32("pos.y") : ReadI24(ref r) * PosStep;
                e.PosZ = wide ? r.ReadF32("pos.z") : ReadI24(ref r) * PosStep;
            }
            if ((mask & Rot) != 0) ReadQuat(ref r, ref e);
            if ((mask & Vel) != 0)
            {
                e.VelX = wide ? r.ReadF32("vel.x") : (short)r.ReadU16("vel.x") * VelStep;
                e.VelY = wide ? r.ReadF32("vel.y") : (short)r.ReadU16("vel.y") * VelStep;
                e.VelZ = wide ? r.ReadF32("vel.z") : (short)r.ReadU16("vel.z") * VelStep;
            }
            if ((mask & Seat) != 0)
            {
                e.ParentId = r.ReadU32("parent_id");
                e.Seat = r.ReadU16("seat");
            }
            if ((mask & Health) != 0) e.Health = r.ReadU16("health");
            if ((mask & Flags) != 0) e.Flags = r.ReadU8("flags");
            if ((mask & Pitch) != 0) e.PitchQ = r.ReadI8("pitch_q");
            _rows[at] = e;
        }

        /// <summary>7 bits a byte, the lowest first; the top bit says there is more.</summary>
        private static uint ReadId(ref WireReader r)
        {
            ulong v = 0;
            for (int shift = 0; shift < 35; shift += 7)
            {
                byte b = r.ReadU8("row id");
                v |= (ulong)(b & 0x7f) << shift;
                if (b < 0x80)
                {
                    if (v > uint.MaxValue) break;
                    return (uint)v;
                }
            }
            throw new WireException("snapshot_delta: an entity id over 32 bits");
        }

        private static int ReadI24(ref WireReader r)
        {
            int v = r.ReadU16("pos") | r.ReadU8("pos") << 16;
            return v << 8 >> 8;
        }

        /// <summary>The three smaller components in 15 bits each, which one is missing in 2, and a bit that is set unless there is no rotation at all.</summary>
        private static void ReadQuat(ref WireReader r, ref EntityRow e)
        {
            ulong bits = r.ReadU32("quat") | (ulong)r.ReadU16("quat") << 32;
            int big = bits >> 47 == 0 ? -1 : (int)(bits >> 45 & 3);
            double rest = 1;
            float x = 0, y = 0, z = 0, w = 0;
            for (int i = 0; i < 4 && big >= 0; i++)
            {
                if (i == big) continue;
                double c = ((int)(bits & 0x7fff) - QuatLimit) / QuatScale;
                bits >>= 15;
                rest -= c * c;
                Set(i, (float)c);
            }
            if (big >= 0) Set(big, (float)Math.Sqrt(Math.Max(rest, 0)));
            e.QuatX = x; e.QuatY = y; e.QuatZ = z; e.QuatW = w;

            void Set(int i, float c)
            {
                if (i == 0) x = c;
                else if (i == 1) y = c;
                else if (i == 2) z = c;
                else w = c;
            }
        }
    }
}
