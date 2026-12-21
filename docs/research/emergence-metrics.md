# Emergence metrics

How we measure what a population did: cycles, extinction, herding and pack hunting. The
code is `src/herdmind/eval/world_metrics.py`, and the numbers that define each metric
(peak size, burn-in, cycle gates) are in `configs/metrics/world.yaml`. Every metric is
computed offline from a run folder, from the board after each step (`ledger.jsonl`) and
the births and deaths (`events.jsonl`), and each has a test on a hand-made trajectory.

```
uv run python scripts/world_metrics.py runs/<batch>
```

prints mean ± std over the seeds of each setup, together with the definitions it used.

Two rules apply to all of them. They are **reported, never tuned for**: balance aims at
worlds where both species can survive, never at a behaviour. And a number means little
on its own: a brain's result is read against the `random` brain on the same world.

The metrics were first defined on 2026-11-10, before any code, and changed as they were
built and as the world's laws changed. This page describes them as implemented. The
first plan also had an alarm-call survival metric; the call action it needed was never
built (animals hear others that move instead), so that metric does not exist.

## Population dynamics

| Key | Meaning |
|---|---|
| `sheep_extinction_step`, `wolf_extinction_step` | first step with none left; the last step if the species survives |
| `coexistence_steps` | steps until the first species dies out; the last step if both survive |
| `sheep_peaks`, `wolf_peaks` | population peaks while both species are alive. A peak must rise and then fall by 20 % of the series' highest value, so small wobbles do not count |
| `predator_lag`, `predator_lag_r` | the lag (up to 150 steps) at which the wolf count best follows the sheep count, and its correlation. Reported only when both species peak at least twice |
| `cycle_period`, `spectral_purity`, `cycle_lag` | the dominant period of the sheep series, how much of the spectrum it holds, and the wolf lag within one period |
| `lv_r2` | how well each species' growth rate follows the other's head count, as Lotka–Volterra predicts |

In a predator–prey cycle, wolves peak after sheep, so the best lag is positive with a
positive correlation. Both series lose their straight-line trend first: two populations
that merely decline together would otherwise correlate at every lag. The best of 151 lags
is biased upward, which is why the lag is reported only for runs that actually cycle.

**Cycle period.** After a burn-in of the first 10 % of steps, the sheep series $x(t)$ of
length $M$ is detrended and transformed with an FFT, giving power
$P(f_k) = \frac{1}{M}|X(f_k)|^2$ at $f_k = k/M$ for $k = 1, \dots, \lfloor M/2 \rfloor$.
With $k^\ast$ the strongest frequency,

$$T_{\text{cycle}} = \frac{M}{k^\ast}, \qquad \rho_{\text{spec}} = \frac{P(f_{k^\ast})}{\sum_{k \ge 1} P(f_k)}.$$

The period is reported only if $\rho_{\text{spec}} \ge 0.15$ and $k^\ast \ge 2$ (at least
two full cycles in the window); otherwise it is NaN and the purity is still reported.
`cycle_lag` is the positive lag below one period with the highest positive correlation
between sheep and later wolves.

**Lotka–Volterra fit.** For each species, the one-step per-capita growth rate
$(N(t+1) - N(t)) / N(t)$ is regressed on the other species' count, over steps where both
are alive. `lv_r2` is the mean $R^2$ of the two fits.

## Clustering, compared with chance

Clustering metrics count neighbours within the world's `laws.pack_radius` (Chebyshev
distance on the torus, so a radius of 1 is the 3 × 3 block around an animal). They divide
what was seen by what animals placed uniformly at random on the walkable cells would give,
so **1.0 means no more grouped than chance**.

- `sheep_cohesion`, `wolf_cohesion`: same-species neighbour pairs over all steps, divided
  by the pairs expected at random. Pairs are pooled over steps, not averaged as per-step
  ratios: two survivors standing side by side would read about 40 times random and swamp
  the steps with a real population.
- A child is born on its parent's cell, so a breeding population reads a little above 1.0
  under any brain. That is one more reason to compare against `random`.

## Herd movement

After the burn-in, for each step the sheep alive on both boards are matched by id. Each
sheep's heading $\hat{\mathbf{v}}_i$ is its displacement divided by its length (zero for a
sheep that stayed). The Vicsek order parameter of the step is

$$\Phi_t = \frac{1}{N_t} \Big\| \sum_{i} \hat{\mathbf{v}}_i(t) \Big\|,$$

1 when every sheep moves the same way and near 0 when headings are unrelated.
`sheep_alignment` is its mean over steps with at least two sheep.

Sheep that stand still in a tight group have $\Phi_t = 0$, so it is paired with
`sheep_nnd`: the mean distance to the nearest other sheep, divided by
$\tfrac12\sqrt{A/N}$, the spacing expected for $N$ sheep scattered at random over $A$
walkable cells. Below 1 means closer than chance.

## Pack hunting

A lone wolf can kill under every predation law; in some, other wolves nearby only raise
the odds. So pack hunting is measured, never forced. For each kill, the metric counts the wolves within `pack_radius` of the killer
after that step, the killer included. Wolves born that step are left out, because a pup
appears on its parent's cell.

| Key | Meaning |
|---|---|
| `kills` | kills found |
| `pack_kill_share` | share of kills made with at least one other wolf near |
| `wolves_per_kill` | mean wolves near a kill, killer included |
| `pack_ratio` | extra wolves seen at kills over the extra wolves expected if the other wolves stood at random |

All three are NaN in a run with no kills, so a run without predation never reads as solo
hunting. Company is counted after the step's upkeep, so a pack mate that starved that same
step is missing and packs are slightly undercounted.

## References

- Muro, C., Escobedo, R., Spector, L., & Coppinger, R. P. (2011). Wolf-pack (*Canis
  lupus*) hunting strategies emerge from simple rules in computational simulations.
  *Behavioural Processes*, 88(3), 192–197.
- Escobedo, R., Muro, C., Spector, L., & Coppinger, R. P. (2014). Group size, individual
  role differentiation and effectiveness of cooperation in a homogeneous group of hunters.
  *Journal of the Royal Society Interface*, 11(95).
- Vicsek, T., Czirók, A., Ben-Jacob, E., Cohen, I., & Shochet, O. (1995). Novel type of
  phase transition in a system of self-driven particles. *Physical Review Letters*, 75(6),
  1226–1229.
- Couzin, I. D., Krause, J., James, R., Ruxton, G. D., & Franks, N. R. (2002). Collective
  memory and spatial sorting in animal groups. *Journal of Theoretical Biology*, 218(1),
  1–11.
- Lotka, A. J. (1925). *Elements of Physical Biology*. Williams & Wilkins.
- Volterra, V. (1926). Fluctuations in the abundance of a species considered
  mathematically. *Nature*, 118, 558–560.
- Wilensky, U. (1997). NetLogo Wolf Sheep Predation model. Center for Connected Learning
  and Computer-Based Modeling, Northwestern University.
