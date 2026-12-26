// What freight costs and brings (docs/FRONTIER-WAR.md "Freight"), with the same
// sums as the server's (server/internal/war/war.go Price and Trade): for the
// places we are told of, so that a haul can be planned. The server has the last word.

using System;
using System.Collections.Generic;
using System.Linq;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game
{
    public static class WarMarket
    {
        /// <summary>One place that would buy a load, and for how much.</summary>
        public struct Offer
        {
            public WarPlace Place;
            public int Cases, Credits;
            public double Metres;
        }

        private static WarRules.Kind KindOf(WarRules r, WarPlace p) => r.Kinds != null && r.Kinds.TryGetValue(p.Kind, out WarRules.Kind k) ? k : null;

        public static double Holds(WarRules r, WarPlace p, string good) => KindOf(r, p)?.Holds(good) ?? 0;

        /// <summary>The next case before the fee, 0 where there is no trade in it.</summary>
        public static double Price(WarRules r, WarPlace p, string good, double stock)
        {
            WarRules.Kind k = KindOf(r, p);
            double holds = k?.Holds(good) ?? 0;
            if (holds == 0) return 0;
            double start = good == Freight.Raw ? r.Price.Raw * k.PaysRaw : r.Price.Supply * k.Pays;
            return start * (2 - 1.5 * Math.Min(stock / holds, 1));
        }

        /// <summary>
        /// Buying (n above 0) or selling (below): how many cases it could be now, and
        /// what they cost, below 0 what they bring.
        /// </summary>
        public static (int Cases, int Credits) Quote(WarRules r, WarPlace p, string good, int n)
        {
            double stock = p.Stock(good), holds = Holds(r, p, good), sum = 0;
            double least = good == Freight.Supply ? r.Supplied * holds : 0;
            int cases = 0;
            for (; cases < n && stock - 1 >= least; cases++)
            {
                stock--;
                sum += Price(r, p, good, stock) * (1 + r.Price.Fee);
            }
            for (; cases > n && stock + 1 <= holds; cases--)
            {
                sum -= Price(r, p, good, stock);
                stock++;
            }
            return (cases, (int)Math.Ceiling(sum));
        }

        /// <summary>A counter serves its own members and guests; nobody's serves nobody.</summary>
        public static bool Serves(WarPlace p, string mine) => p.Owner != "" && (string.IsNullOrEmpty(mine) || mine == p.Owner);

        /// <summary>Where else n cases would sell best, for what the places have in store now.</summary>
        public static List<Offer> Elsewhere(WarState war, WarPlace from, string good, int n, int most = 3)
        {
            if (n <= 0) return new List<Offer>();
            Dictionary<string, double> far = war.RoadsFrom(from.Id);
            return war.Places.Values.Where(p => p != from && p.Known && Serves(p, war.Mine) && far.ContainsKey(p.Id))
                .Select(p =>
                {
                    (int cases, int credits) = Quote(war.Rules, p, good, -n);
                    return new Offer { Place = p, Cases = -cases, Credits = -credits, Metres = far[p.Id] };
                })
                .Where(o => o.Cases > 0).OrderByDescending(o => o.Credits).ThenBy(o => o.Metres).Take(most).ToList();
        }

        /// <summary>Hours until its supply is gone if nothing comes; infinite where it makes more than it uses.</summary>
        public static double Lasts(WarRules r, WarPlace p)
        {
            WarRules.Kind k = KindOf(r, p);
            double less = k == null ? 0 : k.Uses - k.Supply;
            return less <= 0 ? double.PositiveInfinity : p.Now.Supply / less;
        }
    }
}
