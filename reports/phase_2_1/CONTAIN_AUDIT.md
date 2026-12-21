## Intervention compatibility

**High severity, verified.** The old checkpoint saved treatment arrays and a count, while the simulator gated those arrays on a nonempty history. Restoring an episode silently dropped the effects. Treatment availability now depends on buffer values. History and decay parameters round-trip. Snapshots are for the same static scenario, model configuration and substep count. The representation contains NumPy arrays and is an in-memory checkpoint.

| Action | Rule | Independent evidence |
|---|---|---|
| Control line | Permanent on eligible unburned cells. No retroactive action on burning or consumed cells. Zero strength is inert. | A line added after fractional travel stops that crossing. Invalid, unknown and NB walls hold at 0.05 and 1.5 m/s. |
| Retardant | Fractional strength s in [0,1] gives multiplier 1 − s. Keep the strongest remaining application. Deficit halves in 240 min and expires below 0.0001. | 0.99 on one cell reduced downstream spread versus untreated Rothermel. Deficit measured at 240 min was 0.495 within 10⁻⁵. |
| Water | Strength in moisture percentage points, additive to 150. Dead 1/10/100-hour increments use 1/0.5/0.25 shares. Half-life 90 min, expiry below 0.01 point. | 100 points reduced downstream spread, leaving 50 at 90 min within 10⁻⁵. |
| Burnout | The previous implementation created an instant barrier. Explicit ignition and fuel consumption are unresolved. | Positive requests on eligible cells now raise `NotImplementedError`. No silent barrier. |

Paired coordinates are deduplicated. The environment ignores out-of-domain targets and rejects fractional coordinates. Effects are held over each integration substep, then decay exponentially. Both transient actions expired by the long-duration probe, restored exactly through three further steps and preserved arrival history. The half-lives, cutoffs and dose responses are assumptions. A physical dose-to-area model, observed intervention outcomes and measured extinction probability are unavailable. Isotropic CA supports lines and retardant, and has no moisture response. Anisotropic CA uses the 1-hour water increment. Persistence is the zero-growth control. The interface is usable for controlled synthetic scenarios only. No agents, routing, resource optimization or real-world efficacy claims are included.
