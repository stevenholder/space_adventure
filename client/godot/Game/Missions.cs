// Phase 10 client state: the journal and the party, as VIEWS of what the
// server said. Nothing here decides anything — cmds go out, events and
// results come back, these classes remember the latest word.

using System;
using System.Collections.Generic;
using SpaceAdventure.Net;
using Newtonsoft.Json;

namespace SpaceAdventure.Game
{
    public class MissionRow
    {
        public string id;
        public string type;
        public string name;
        public string text;
        public int count;
        public string item;
        public string poi;
        public long reward;
        public int cooldown_minutes;
    }

    public class MissionStateRow
    {
        public bool active;
        public int count;
        public int done;
        public long ready_ms; // unix time from which it can be taken again

        /// <summary>Whole minutes until then, 0 when it can be taken; a wrong clock here never says more than the job's own wait.</summary>
        public int WaitMinutes(MissionRow job, long nowMs) =>
            ready_ms <= nowMs || job == null ? 0 : (int)Math.Min(job.cooldown_minutes, (ready_ms - nowMs + 59_999) / 60_000);
    }

    /// <summary>The journal: offers from the last board visit, live state.</summary>
    public sealed class MissionLog
    {
        public readonly List<MissionRow> Offers = new List<MissionRow>();
        public readonly Dictionary<string, MissionStateRow> State =
            new Dictionary<string, MissionStateRow>();

        /// <summary>The live priority offer, null when none/claimed away.</summary>
        public string PriorityMission;

        // A pin controls navigation only. Empty means the player explicitly cleared the tracker.
        private string tracked;
        public string Tracked
        {
            get
            {
                if (tracked == "") return null;
                if (tracked != null && State.TryGetValue(tracked, out var current) && current.active) return tracked;
                foreach (var pair in State)
                    if (pair.Value.active) return tracked = pair.Key;
                return tracked = null;
            }
        }

        public void ToggleTracking(string id)
        {
            if (State.TryGetValue(id, out var mission) && mission.active)
                tracked = Tracked == id ? "" : id;
        }
        public string PriorityPoi;
        public float PriorityUntil; // (float)Clock.Now when the toast stops shouting

        public void OnListResult(string body)
        {
            // Newtonsoft: offers is an array, state a map — JsonUtility can
            // read neither shape.
            var parsed = Newtonsoft.Json.Linq.JObject.Parse(body);
            Offers.Clear();
            var offers = parsed["offers"];
            if (offers != null)
            {
                foreach (var o in offers)
                    Offers.Add(o.ToObject<MissionRow>());
            }
            var state = parsed["state"];
            if (state != null)
            {
                foreach (var kv in (Newtonsoft.Json.Linq.JObject)state)
                    State[kv.Key] = kv.Value.ToObject<MissionStateRow>();
            }
        }

        public void OnProgress(string data)
        {
            var p = JsonConvert.DeserializeObject<ProgressEvent>(data);
            if (p == null || string.IsNullOrEmpty(p.id)) return;
            if (!State.TryGetValue(p.id, out var st))
                State[p.id] = st = new MissionStateRow { active = true };
            st.count = p.count;
        }

        public void OnComplete(string data)
        {
            var p = JsonConvert.DeserializeObject<CompleteEvent>(data);
            if (p == null || string.IsNullOrEmpty(p.id)) return;
            if (State.TryGetValue(p.id, out var st))
            {
                st.active = false;
                st.count = 0;
                st.done++;
            }
            LastCompleted = p.id;
            LastCompletedCredits = p.credits;
            LastCompletedAt = (float)Clock.Now;
            if (p.id == PriorityMission) PriorityMission = null;
            // Playtest 2026-12-20: a kill mission pays at the last kill, and
            // this event was the only word of it -- the wallet read 13 CR
            // instead of 213 until a rejoin. `credits` is the REWARD, not the
            // new total (PROTOCOL 0x0008), so Boot asks for the wallet.
            WalletStale = true;
            string name = Offers.Find(o => o.id == p.id)?.name;
            Payouts.Add(new Payout { Id = p.id, Name = name ?? "", Credits = p.credits }); // unnamed when no board was ever listed
        }

        /// <summary>A mission paid out: the wallet the client shows is old until the next inventory reply.</summary>
        public bool WalletStale;

        /// <summary>True once per payout: Boot sends the inventory cmd.</summary>
        public bool TakeWalletStale()
        {
            bool was = WalletStale;
            WalletStale = false;
            return was;
        }

        public sealed class Payout
        {
            public string Id;
            public string Name;
            public long Credits;
            public float ShownAt = -1f; // -1 until it reaches the banner
        }

        /// <summary>Payouts waiting for, or on, the banner, oldest first. Queued: two at once (a party bounty) or one under another shout both show.</summary>
        public readonly List<Payout> Payouts = new List<Payout>();
        public const float PayoutSeconds = 5f;

        /// <summary>
        /// The banner line for the payout on show, or null. Each one's clock
        /// starts when it is first shown, so a payout that lands under the
        /// priority shout (or behind another payout) waits instead of
        /// expiring unseen.
        /// </summary>
        public string PayoutBanner(float now)
        {
            while (Payouts.Count > 0)
            {
                Payout p = Payouts[0];
                if (p.ShownAt < 0) p.ShownAt = now;
                if (now - p.ShownAt < PayoutSeconds)
                    return "MISSION COMPLETE  ·  " + (p.Name == "" ? "" : p.Name.ToUpperInvariant() + "  ·  ") + $"+{p.Credits} CR"
                        + (Payouts.Count > 1 ? $"  (+{Payouts.Count - 1} more)" : "");
                Payouts.RemoveAt(0);
            }
            return null;
        }

        public void OnPriorityOffer(string data)
        {
            var p = JsonConvert.DeserializeObject<OfferEvent>(data);
            if (p == null) return;
            PriorityMission = p.id;
            PriorityPoi = p.poi;
            PriorityUntil = (float)Clock.Now + 12f;
            ClaimNote = null;
            // A bounty is never listed at a board, so the journal would show
            // the raw id once it is active; give it a row with a name.
            if (Offers.Find(o => o.id == p.id) == null)
                Offers.Add(new MissionRow { id = p.id, type = "bounty", name = $"Bounty: warlord at {p.poi}", poi = p.poi });
        }

        /// <summary>The accept/claim in flight, so its result can land on the right row.</summary>
        public string PendingAccept;
        /// <summary>Why the last claim was refused, for the journal; null when none.</summary>
        public string ClaimNote;

        public void OnAcceptSent(string id)
        {
            PendingAccept = id;
            ClaimNote = null;
        }

        /// <summary>
        /// The server's answer to mission_accept carries no id and no state,
        /// and nothing else tells this client the journal changed until the
        /// next board listing -- so the row is updated here. A refusal
        /// reverts the board's optimistic activation and says why.
        /// </summary>
        public void OnAcceptResult(bool ok, string body)
        {
            string id = PendingAccept;
            PendingAccept = null;
            if (id == null) return;
            if (ok)
            {
                if (State.TryGetValue(id, out var st)) { st.active = true; st.count = 0; }
                else State[id] = new MissionStateRow { active = true };
                if (id == PriorityMission) PriorityMission = null;
                return;
            }
            if (State.TryGetValue(id, out var was)) was.active = false;
            string reason = "refused";
            try { reason = Newtonsoft.Json.Linq.JObject.Parse(body ?? "{}")["reason"]?.ToString() ?? reason; } catch (JsonException) { }
            ClaimNote = reason switch
            {
                "claimed" => "bounty already claimed by another party",
                "no_bounty" => "that bounty is gone",
                _ => $"refused: {reason}",
            };
            // A dead bounty offer stops shouting.
            if (id == PriorityMission && (reason == "claimed" || reason == "no_bounty")) PriorityMission = null;
        }

        public string LastCompleted;
        public long LastCompletedCredits;
        public float LastCompletedAt = -999f;

        /// <summary>A party member pushed a quest into this journal.</summary>
        public string LastSharedBy;
        public string LastSharedName;
        public float LastSharedAt = -999f;

        public void OnShared(string data)
        {
            var parsed = Newtonsoft.Json.Linq.JObject.Parse(data);
            var row = parsed["mission"]?.ToObject<MissionRow>();
            if (row == null || string.IsNullOrEmpty(row.id)) return;
            // The recipient may never have visited a board: the template
            // rides the event so the journal can NAME the quest.
            if (Offers.Find(o => o.id == row.id) == null) Offers.Add(row);
            if (!State.TryGetValue(row.id, out var st))
                State[row.id] = st = new MissionStateRow();
            st.active = true;
            st.count = 0;
            LastSharedBy = (string)parsed["from"] ?? "";
            LastSharedName = row.name;
            LastSharedAt = (float)Clock.Now;
        }

        private class ProgressEvent { public string id { get; set; } public int count { get; set; } public int goal { get; set; } }
        private class CompleteEvent { public string id { get; set; } public long credits { get; set; } }
        private class OfferEvent { public string id { get; set; } public string poi { get; set; } public int expires_s { get; set; } }
    }

    /// <summary>The party roster and the pending invite, from events.</summary>
    public sealed class PartyState
    {
        /// <summary>id is 0 for one who is not drawn here: in another place, or away.</summary>
        public readonly List<(uint id, string name, string place, bool away)> Members = new List<(uint, string, string, bool)>();
        public uint PendingFrom;
        public string PendingName = "";
        public float PendingAt = -999f;

        public bool InParty => Members.Count > 0;

        public void OnUpdate(string data)
        {
            Members.Clear();
            var parsed = Newtonsoft.Json.Linq.JObject.Parse(data);
            var members = parsed["members"];
            if (members == null) return;
            foreach (var m in members)
                Members.Add(((uint)m["id"], (string)m["name"], (string)m["place"] ?? "", (bool?)m["away"] ?? false));
        }

        /// <summary>We crossed to another host: everyone has the id they have there, until it says more.</summary>
        public void Arrive(IReadOnlyDictionary<uint, uint> ids)
        {
            for (int i = 0; i < Members.Count; i++)
            {
                var m = Members[i];
                Members[i] = (ids.TryGetValue(m.id, out uint now) ? now : 0, m.name, m.place, m.away);
            }
        }

        /// <summary>Where a member is that is not here, "" when they are.</summary>
        public static string Where((uint id, string name, string place, bool away) m, IEnumerable<PlaceDef> places)
        {
            if (m.away) return "offline";
            if (m.place == "") return "";
            if (places != null)
                foreach (PlaceDef p in places)
                    if (p.Id == m.place) return p.Name;
            return m.place;
        }

        public void OnInvited(string data)
        {
            var p = JsonConvert.DeserializeObject<InviteEvent>(data);
            if (p == null) return;
            PendingFrom = p.from;
            PendingName = p.name ?? "";
            PendingAt = (float)Clock.Now;
        }

        private class InviteEvent { public uint from { get; set; } public string name { get; set; } }
    }
}
