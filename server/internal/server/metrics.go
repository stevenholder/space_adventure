package server

import (
	"github.com/prometheus/client_golang/prometheus"

	"space-adventure/server/internal/protocol"
)

// tickSeconds is the one number that says whether the sim is keeping up:
// wall time of a full tick (step + encode + fan-out) against the 50 ms
// budget of 20 Hz. The "slow tick" log line in tick() fires past 5 ms;
// this is the same measurement as a distribution instead of an alarm.
//
// Registered on the default registry so cmd/server's /metrics sees it
// without plumbing; the registry is process-global and New() runs many
// times in tests, so the histogram is a package var, not a Server field.
var tickSeconds = prometheus.NewHistogram(prometheus.HistogramOpts{
	Name:    "space_adventure_tick_seconds",
	Help:    "Wall time of one simulation tick (step + encode + fan-out).",
	Buckets: prometheus.ExponentialBuckets(0.0005, 2, 10), // 0.5 ms .. 256 ms
})

// tickPhase splits tickSeconds by what the time went to, so a slow tick
// names its cause. The phases of one tick add up to tickSeconds:
//
//	lock    waiting for the world lock (commands and joins hold it)
//	sim     movement, NPCs, projectiles, vitals, channels
//	encode  the shared snapshot body
//	fanout  queueing the snapshot and events, one copy per client
//	after   machines, and the work done once the lock is dropped
//
// The buckets are finer than tickSeconds' around the 40 ms target and the
// 50 ms budget.
var tickPhase = prometheus.NewHistogramVec(prometheus.HistogramOpts{
	Name:    "space_adventure_tick_phase_seconds",
	Help:    "Wall time of one simulation tick by phase.",
	Buckets: tickBuckets,
}, []string{"phase"})

// tickLate is how long after its scheduled time a tick began: time lost to
// the previous tick, the Go scheduler or a CPU limit, which tickSeconds
// cannot see. A ticker drops the ticks it cannot deliver, so a deadline
// missed outright shows as a tick rate below 20 Hz.
var tickLate = prometheus.NewHistogram(prometheus.HistogramOpts{
	Name:    "space_adventure_tick_late_seconds",
	Help:    "Delay between a tick's scheduled time and its start.",
	Buckets: tickBuckets,
})

var tickBuckets = []float64{.00005, .0001, .0002, .0005, .001, .002, .003, .005, .0075, .01, .015, .02, .03, .04, .05, .075, .1, .25}

// crossings counts ships of the mesh by what became of them here: left,
// arrived, refused_<reason>. freezeSeconds is how long a ship stood still at
// the border until that was known (SERVER-MESH "A crossing": 150 ms at p95).
var (
	crossings = prometheus.NewCounterVec(prometheus.CounterOpts{
		Name: "space_adventure_mesh_crossings_total",
		Help: "Crossings between hosts of the mesh, by outcome.",
	}, []string{"outcome"})
	freezeSeconds = prometheus.NewHistogram(prometheus.HistogramOpts{
		Name:    "space_adventure_mesh_freeze_seconds",
		Help:    "How long a ship was frozen at a border.",
		Buckets: []float64{.01, .025, .05, .075, .1, .15, .25, .5, 1, 2, 5},
	})
)

// Resolved once: the tick observes all five, twenty times a second.
var (
	phaseLock   = tickPhase.WithLabelValues("lock")
	phaseSim    = tickPhase.WithLabelValues("sim")
	phaseEncode = tickPhase.WithLabelValues("encode")
	phaseFanout = tickPhase.WithLabelValues("fanout")
	phaseAfter  = tickPhase.WithLabelValues("after")
)

// joinRefused counts hellos a strict server closed 1008 (Phase 16): a
// climbing count after a release is a client still joining as a guest.
var joinRefused = prometheus.NewCounter(prometheus.CounterOpts{
	Name: "space_adventure_join_refused_total",
	Help: "Hellos closed 1008 because the token owns no account character.",
})

// chatLines counts accepted chat lines (Phase 20). The count is all the
// server keeps of chat: no text is stored or logged.
var chatLines = prometheus.NewCounter(prometheus.CounterOpts{
	Name: "space_adventure_chat_total",
	Help: "Chat lines accepted and broadcast.",
})

// meshRefused counts characters dropped because the database refused their
// save: edited or deleted on the site while playing, or taken by another host
// (docs/SERVER-MESH.md). Always 0 without the mesh.
var meshRefused = prometheus.NewCounter(prometheus.CounterOpts{
	Name: "space_adventure_mesh_refused_total",
	Help: "Characters dropped because this host no longer owned them.",
})

// What players do and how it goes (docs/RUNBOOK.md "Metrics"). Labels have few
// values, none of them a player or a token.
var (
	// logins: in, back (to a body that lost its connection), no_room, seated
	// (already playing), refused (no such character).
	logins = prometheus.NewCounterVec(prometheus.CounterOpts{
		Name: "space_adventure_logins_total", Help: "Hellos, by how they ended.",
	}, []string{"result"})
	// rtt is the way to a player's game and back, measured every 3 s for each.
	rttSeconds = prometheus.NewHistogram(prometheus.HistogramOpts{
		Name: "space_adventure_rtt_seconds", Help: "Round trips to players' games.",
		Buckets: []float64{.01, .02, .035, .05, .075, .1, .15, .2, .3, .5, 1, 2},
	})
	snapshotsDropped = prometheus.NewCounter(prometheus.CounterOpts{
		Name: "space_adventure_snapshots_dropped_total", Help: "Snapshots not sent because the player's line was full.",
	})
	commands = prometheus.NewCounterVec(prometheus.CounterOpts{
		Name: "space_adventure_commands_total", Help: "Commands from players, by what and how they ended.",
	}, []string{"op", "status"})
	deaths = prometheus.NewCounter(prometheus.CounterOpts{
		Name: "space_adventure_player_deaths_total", Help: "Players who died.",
	})
	kills = prometheus.NewCounterVec(prometheus.CounterOpts{
		Name: "space_adventure_kills_total", Help: "What players killed, by archetype; \"target\" for what has none.",
	}, []string{"what"})
	credits = prometheus.NewCounterVec(prometheus.CounterOpts{
		Name: "space_adventure_credits_total", Help: "Credits that came into players' hands and left them.",
	}, []string{"flow"})
	entities = prometheus.NewGaugeVec(prometheus.GaugeOpts{
		Name: "space_adventure_entities", Help: "What is in the world now, by kind.",
	}, []string{"kind"})
	storeSeconds = prometheus.NewHistogramVec(prometheus.HistogramOpts{
		Name: "space_adventure_store_seconds", Help: "Reads and writes of a player in the database.",
		Buckets: []float64{.001, .0025, .005, .01, .025, .05, .1, .25, .5, 1, 2.5, 5},
	}, []string{"op"})
	storeErrors = prometheus.NewCounterVec(prometheus.CounterOpts{
		Name: "space_adventure_store_errors_total", Help: "Reads and writes of a player that failed.",
	}, []string{"op"})
)

// opNames is what the commands are called in space_adventure_commands_total.
var opNames = map[uint16]string{
	protocol.OpMarket: "market", protocol.OpShopList: "shop_list", protocol.OpShopBuy: "shop_buy", protocol.OpShopSell: "shop_sell", protocol.OpShopBuyback: "shop_buyback",
	protocol.OpEquip: "equip", protocol.OpInventory: "inventory", protocol.OpReload: "reload", protocol.OpWield: "wield", protocol.OpUse: "use",
	protocol.OpPartyInvite: "party_invite", protocol.OpPartyRespond: "party_respond", protocol.OpPartyLeave: "party_leave",
	protocol.OpMissionList: "mission_list", protocol.OpMissionAccept: "mission_accept", protocol.OpMissionAbandon: "mission_abandon",
	protocol.OpMissionTurnin: "mission_turnin", protocol.OpMissionShare: "mission_share", protocol.OpSkills: "skills",
	protocol.OpGather: "gather", protocol.OpGatherCancel: "gather_cancel", protocol.OpCraft: "craft", protocol.OpChat: "chat",
	protocol.OpPlace: "place", protocol.OpChestPut: "chest_put", protocol.OpChestTake: "chest_take", protocol.OpDeliver: "deliver",
	protocol.OpPickUp: "pick_up", protocol.OpDrop: "drop", protocol.OpRepair: "repair", protocol.OpRevive: "revive", protocol.OpExecute: "execute",
	protocol.OpGiveUp: "give_up", protocol.OpMachine: "machine", protocol.OpMod: "mod", protocol.OpAmmo: "ammo", protocol.OpLoot: "loot",
	protocol.OpVehicleFetch: "vehicle_fetch", protocol.OpVehicleStore: "vehicle_store",
	protocol.OpVehicleLock: "vehicle_lock", protocol.OpVehicleBreach: "vehicle_breach", protocol.OpEmote: "emote",
	protocol.OpGrab: "grab", protocol.OpLetGo: "let_go",
}

var statusNames = [...]string{"ok", "unknown_op", "malformed", "refused", "rate_limited", "not_found"}

// countCmd counts a command. A game can send any number: those not known are one.
func countCmd(op uint16, status uint8) {
	name, how := opNames[op], "other"
	if name == "" {
		name = "unknown"
	}
	if int(status) < len(statusNames) {
		how = statusNames[status]
	}
	commands.WithLabelValues(name, how).Inc()
}

var kindNames = map[uint16]string{protocol.EntityTypePlayer: "player", protocol.EntityTypeNPC: "npc", protocol.EntityTypeTarget: "target",
	protocol.EntityTypeVehicle: "vehicle", protocol.EntityTypeShip: "ship", protocol.EntityTypeLoot: "loot",
	protocol.EntityTypeProjectile: "projectile", protocol.EntityTypeNode: "node", protocol.EntityTypeStructure: "structure"}

// countEntities says what is in the world. Under s.mu.
func (s *Server) countEntities() {
	n := map[uint16]int{}
	for _, e := range s.worldEnts {
		n[uint16(e.Kind)]++
	}
	n[protocol.EntityTypePlayer] = len(s.clients)
	for kind, name := range kindNames {
		entities.WithLabelValues(name).Set(float64(n[kind]))
	}
}

func init() {
	prometheus.MustRegister(tickSeconds, tickPhase, tickLate, joinRefused, chatLines, meshRefused, crossings, freezeSeconds,
		logins, rttSeconds, snapshotsDropped, commands, deaths, kills, credits, entities, storeSeconds, storeErrors)
	for _, r := range []string{"in", "back", "no_room", "seated", "refused"} {
		logins.WithLabelValues(r) // so that a rate is there from the first one
	}
}
