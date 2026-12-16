# EPANET valve comparisons — draft for independent reproduction

Local observations only, not yet verified against upstream EPANET 3. We compared EPANET 2.2.0 with the EPANET 3 engine embedded in Noria on macOS, using the hydraulic APIs directly. [Source fingerprints](sources.csv) · [observations](results.csv). The inputs are synthetic, with fixed demands, zero junction elevations and no storage. One hydraulic step suffices. Please report the exact revision and build used for independent tests.

## V001 — Is junction demand included at a regulating PRV outlet?

Run [control](PRV-control.inp), then [test](PRV-demand.inp). Move 5 L/s of the original 15 L/s from terminal T to PRV outlet D. The expected balance at D is `Q(V) − Q(B) = demand(D)`. The PRV maintains 30 m outlet pressure head in both cases.

Both engines supply 15 L/s in the control. In the test, both report 10 L/s through B. EPANET 2.2.0 reports 15 L/s through V, but our 3.0 build reports 10 L/s through V and from the only source. Does the fixed-head treatment of D during regulation account for its local withdrawal in current upstream code?

## V002 — Is the lower bound on fully open valve loss intentional?

Run [K = 0.10](TCV-control.inp), then [K = 0.03](TCV-small.inp). V is a 100 mm TCV explicitly set to OPEN in `[STATUS]`. Only the minor loss coefficient changes, not the throttle setting. At 15 L/s compare `H(U) − H(D)` against `K v²/(2g)`.

Both builds give 0.018580 m at K = 0.10. At K = 0.03, 2.2.0 gives 0.005574 m while our 3.0 build still gives 0.018580 m. The local `Valve` implementation applies a minimum coefficient of 0.1. Is that floor required for numerical stability, and how should measured values below 0.1 be represented?
