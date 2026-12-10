# Classifier eval — run `v2-tune`

Scored claims: **30**  ·  errors: 0  ·  not yet run: 0

## Headline

| Dimension | Accuracy | Cohen's κ | Majority baseline |
|---|---|---|---|
| breadth | 0.90 | -0.05 | 0.93 (always 'narrow') |
| posture | 0.77 | 0.00 | 1.00 (always 'defensive') |
| joint | 0.73 | | |

## Collapse check

No single label exceeds 80% of predictions while beating its gold share by 20%+.

| Breadth/posture pair | Gold | Predicted |
|---|---|---|
| broad/defensive | 2 | 0 |
| broad/exploratory | 0 | 1 |
| narrow/defensive | 28 | 23 |
| narrow/exploratory | 0 | 6 |

## Breadth confusion (rows = gold, cols = predicted)

| gold \ pred | broad | narrow | recall |
|---|---|---|---|
| broad | 0 | 2 | 0.00 |
| narrow | 1 | 27 | 0.96 |
| precision | 0.00 | 0.93 | |

## Posture confusion (rows = gold, cols = predicted)

| gold \ pred | defensive | offensive | exploratory | recall |
|---|---|---|---|---|
| defensive | 23 | 0 | 7 | 0.77 |
| offensive | 0 | 0 | 0 | n/a |
| exploratory | 0 | 0 | 0 | n/a |
| precision | 1.00 | n/a | 0.00 | |

## Per patent

| Patent | n | breadth acc | posture acc |
|---|---|---|---|
| US-11000086-B2 | 3 | 1.00 | 1.00 |
| US-11083299-B2 | 3 | 1.00 | 0.67 |
| US-11481487-B2 | 3 | 1.00 | 0.67 |
| US-11578034-B2 | 3 | 0.67 | 1.00 |
| US-11674378-B2 | 3 | 0.67 | 0.67 |
| US-11725734-B2 | 3 | 1.00 | 0.00 |
| US-11766760-B2 | 3 | 1.00 | 1.00 |
| US-11776821-B2 | 3 | 0.67 | 0.67 |
| US-11910707-B2 | 3 | 1.00 | 1.00 |
| US-11981154-B2 | 3 | 1.00 | 1.00 |

## Disagreements (8)

- **US-11674378-B2#14** — gold `broad/defensive`, predicted `narrow/exploratory`
  - model: The claim requires a specific sequence of steps (calculate range, build 3D field from multiple axial positions, compute a 3D gradient field across at least two positions, then correct the range using the 3D field), which together form a fairly specific functional pipeline rather than a single broad concept, narrowing its scope; however, it lacks hardware or numerical specifics typical of a defensive claim, suggesting the applicant is testing how broadly this correction approach can be claimed.
  - labeler: short abstract claim, no specific hardware, covers the general 3D ranging concept
- **US-11481487-B2#19** — gold `narrow/defensive`, predicted `narrow/exploratory`
  - model: The claim requires a specific multi-layer file system architecture (modifiable upper layer image, base lower layer image) and a specific detection logic (object present in upper layer but no corresponding object in base layer) as the trigger for threat detection, which narrows scope beyond generic anomaly detection; however, the broad terms 'potential threat' and 'taking an action' leave the response step undefined, suggesting the applicant is probing how far the layer-comparison concept can be claimed before requiring more specificity.
  - labeler: specific container/multi-layer file system threat detection method; protecting existing security product
- **US-11083299-B2#1** — gold `narrow/defensive`, predicted `narrow/exploratory`
  - model: The claim requires a specific structural chain (base, seat pan, movement support frame, at least two adjustable-length movement support members, actuator, and a rotatably driven drive system) with functional limitations tying each element to a specific rotational adjustment function, reducing scope relative to a generic tilting-seat claim, but it stops short of specifying exact mechanical implementation (e.g., linkage type, gear mechanism), suggesting the applicant is probing claim boundaries around a novel actuator-driven tilt mechanism.
  - labeler: specific mechanical chair components with named parts; protecting existing ergonomic chair product
- **US-11578034-B2#11** — gold `broad/defensive`, predicted `narrow/defensive`
  - model: The claim recites specific structural elements (granulated urea, solid loading conveyor, reaction vessel, solids removal filtration facility, storage tank) and a specific process sequence, which together constrain the claim to a particular implementation rather than covering the general concept of making glycerol carbonate from urea and glycerol.
  - labeler: general reactor setup description, no specific chemical parameters
- **US-11725734-B2#1** — gold `narrow/defensive`, predicted `narrow/exploratory`
  - model: The claim requires a specific structural asymmetry (support member inner radial end asymmetrical about the centerline and/or having varying radial distance) combined with a functional result (varying contact pressure around the sealing interface), which together narrow the claim to a particular design approach rather than covering all seal assemblies broadly; the 'and/or' and open-ended variation language suggest the applicant is probing how broadly the asymmetry concept can be claimed while still covering multiple implementations.
  - labeler: specific mechanical seal geometry with asymmetric support member; varying contact pressure; protecting existing rotating equipment seal product
- **US-11725734-B2#15** — gold `narrow/defensive`, predicted `narrow/exploratory`
  - model: The claim requires a specific structural combination (rigid support member with asymmetric inner edge, sealing member with lip attached to that asymmetric edge) and a functional result (contact pressure varying about the sealing interface perimeter), which together narrow scope beyond a generic seal assembly, but the asymmetry/pressure-variation concept is described generally enough that it reads like an attempt to claim a new design principle broadly within its specific structural framing.
  - labeler: specific mechanical seal geometry with asymmetric support member; varying contact pressure; protecting existing rotating equipment seal product
- **US-11725734-B2#18** — gold `narrow/defensive`, predicted `narrow/exploratory`
  - model: The claim requires a specific structural combination (rigid support member with axial/radial portions, inner edge with varying radial distance from centerline, sealing member with lip attached to that inner edge) plus a functional result (contact pressure varying about the sealing interface), which together constrain the claim to a particular non-circular or profiled sealing geometry rather than covering seals generally.
  - labeler: specific mechanical seal geometry with asymmetric support member; varying contact pressure; protecting existing rotating equipment seal product
- **US-11776821-B2#9** — gold `narrow/defensive`, predicted `broad/exploratory`
  - model: The claim recites a functional process (dispense, contact, fill) involving a protrusion of defined lateral width relative to die spacing, but does not specify protrusion material, shape, height, dispensing mechanism, or underfill composition, leaving many implementation paths covered while being tied to a specific structural relationship (protrusion width vs. die spacing) that narrows it somewhat from a fully generic underfill method.
  - labeler: specific semiconductor packaging geometry with substrate protrusion; protecting existing advanced chip packaging product
