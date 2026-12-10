# Classifier eval — run `v3-tune`

Scored claims: **30**  ·  errors: 0  ·  not yet run: 0

## Headline

| Dimension | Accuracy | Cohen's κ | Majority baseline |
|---|---|---|---|
| breadth | 0.90 | -0.05 | 0.93 (always 'narrow') |
| posture | 0.67 | 0.00 | 1.00 (always 'defensive') |
| joint | 0.63 | | |

## Collapse check

No single label exceeds 80% of predictions while beating its gold share by 20%+.

| Breadth/posture pair | Gold | Predicted |
|---|---|---|
| broad/defensive | 2 | 0 |
| broad/offensive | 0 | 1 |
| narrow/defensive | 28 | 20 |
| narrow/exploratory | 0 | 7 |
| narrow/offensive | 0 | 2 |

## Breadth confusion (rows = gold, cols = predicted)

| gold \ pred | broad | narrow | recall |
|---|---|---|---|
| broad | 0 | 2 | 0.00 |
| narrow | 1 | 27 | 0.96 |
| precision | 0.00 | 0.93 | |

## Posture confusion (rows = gold, cols = predicted)

| gold \ pred | defensive | offensive | exploratory | recall |
|---|---|---|---|---|
| defensive | 20 | 3 | 7 | 0.67 |
| offensive | 0 | 0 | 0 | n/a |
| exploratory | 0 | 0 | 0 | n/a |
| precision | 1.00 | 0.00 | 0.00 | |

## Per patent

| Patent | n | breadth acc | posture acc |
|---|---|---|---|
| US-11000086-B2 | 3 | 1.00 | 1.00 |
| US-11083299-B2 | 3 | 1.00 | 0.33 |
| US-11481487-B2 | 3 | 1.00 | 0.33 |
| US-11578034-B2 | 3 | 0.67 | 1.00 |
| US-11674378-B2 | 3 | 0.67 | 0.67 |
| US-11725734-B2 | 3 | 1.00 | 0.33 |
| US-11766760-B2 | 3 | 1.00 | 0.33 |
| US-11776821-B2 | 3 | 0.67 | 0.67 |
| US-11910707-B2 | 3 | 1.00 | 1.00 |
| US-11981154-B2 | 3 | 1.00 | 1.00 |

## Disagreements (11)

- **US-11766760-B2#1** — gold `narrow/defensive`, predicted `narrow/exploratory`
  - model: The claim requires a specific multi-step flow-splitting and rejoining architecture (gap with two passageways, bypass flow configured for minimal back pressure, specific upstream/downstream locations) rather than just claiming comminution via a gap, adding several functional and structural constraints that narrow scope; the unusual bypass-flow approach suggests the applicant is staking out a novel combination whose enforceable breadth against alternative designs is untested.
  - labeler: near-duplicate claims, same mechanical grinding method with minor variations; posture: this is protecting a specific mechanical grinding process, not blocking a whole space
- **US-11766760-B2#7** — gold `narrow/defensive`, predicted `narrow/exploratory`
  - model: The claim requires a specific flow-splitting and rejoining structure (splitting at a defined upstream location, curving the second flow away, recombining downstream) around a gap used for particle size reduction, which adds multiple specific functional/spatial limitations beyond a generic comminution method, making it narrower than a bare 'pass particles through a gap to reduce size' claim, while the use of functional recitations (curving, splitting, rejoining) without hard structural detail suggests the applicant is probing claim scope rather than locking into one build or clearly blocking all competitor designs.
  - labeler: near-duplicate claims, same mechanical grinding method with minor variations; posture: this is protecting a specific mechanical grinding process, not blocking a whole space
- **US-11674378-B2#14** — gold `broad/defensive`, predicted `narrow/exploratory`
  - model: The claim requires a specific multi-step sequence (range calculation, 3D field combination from multiple axial positions, 3D gradient field calculation, and range correction using the 3D field) that together constitute a particular technical approach rather than a generic ranging method, narrowing scope beyond a simple 'calculate range using magnetic fields' claim; the combination of these specific steps suggests the applicant is testing how much of this novel correction workflow can be claimed together.
  - labeler: short abstract claim, no specific hardware, covers the general 3D ranging concept
- **US-11481487-B2#1** — gold `narrow/defensive`, predicted `narrow/offensive`
  - model: The claim requires a specific layered-file-system architecture (modifiable image upper layer vs. base image lower layer) and a particular detection method (comparing objects across layers to find modifications) before threat detection, which narrows it to a defined technical context, but within that context the comparison and detection steps are described functionally/generically enough to cover many implementations, suggesting an attempt to broadly block container/layered-filesystem security monitoring approaches.
  - labeler: specific container/multi-layer file system threat detection method; protecting existing security product
- **US-11481487-B2#19** — gold `narrow/defensive`, predicted `narrow/offensive`
  - model: The claim requires a specific multi-layer file system architecture (base image/lower layer vs modifiable image/upper layer) and a particular detection logic (absence of a corresponding base-layer object for an upper-layer object), which narrows it to a specific technical approach, but within that approach it is written generically enough (no specific algorithms, data structures, or action types) to cover many implementations of container/overlay-filesystem threat detection.
  - labeler: specific container/multi-layer file system threat detection method; protecting existing security product
- **US-11083299-B2#1** — gold `narrow/defensive`, predicted `narrow/exploratory`
  - model: The claim stacks multiple functional limitations (actuator providing rotational adjustment about one of two perpendicular axes, drive system adjusting length of movement support members, rotatably driven adjustment system) that together constrain the implementation beyond a generic adjustable chair, but it avoids specific structural details (gear types, linkage geometry, actuator type), suggesting an attempt to claim a broad mechanism concept while still tying it to a fairly specific functional architecture.
  - labeler: specific mechanical chair components with named parts; protecting existing ergonomic chair product
- **US-11083299-B2#7** — gold `narrow/defensive`, predicted `narrow/exploratory`
  - model: The claim adds multiple specific functional and structural constraints (flexible movement support members, rotation about one of two perpendicular axes, length-adjustment via actuator, and a rotatably driven drive system), each narrowing the scope, suggesting an attempt to claim a particular flexible-member/rotary-drive mechanism rather than all ways to achieve seat tilt.
  - labeler: specific mechanical chair components with named parts; protecting existing ergonomic chair product
- **US-11578034-B2#11** — gold `broad/defensive`, predicted `narrow/defensive`
  - model: The claim specifies a particular process architecture (granulated urea fed via a solid loading conveyor into a reaction vessel already containing glycerol, agitation/thermal treatment, a dedicated solids removal filtration facility, and a collect-or-recycle step) rather than claiming glycerol carbonate synthesis generally, so these added structural/sequential elements narrow its scope and suggest it is meant to protect a specific built process flow.
  - labeler: general reactor setup description, no specific chemical parameters
- **US-11725734-B2#1** — gold `narrow/defensive`, predicted `narrow/exploratory`
  - model: The claim requires a specific structural feature (support member radial portion asymmetrical about centerline and/or with varying radial distance) combined with a functional result (varying contact pressure about the sealing interface), which together narrow the claim beyond a generic seal assembly, but the broad alternative language ('and/or') and lack of precise geometric or numerical bounds suggest the applicant is probing claim scope rather than locking in one defensive design or sweeping broadly across all seal variants.
  - labeler: specific mechanical seal geometry with asymmetric support member; varying contact pressure; protecting existing rotating equipment seal product
- **US-11725734-B2#18** — gold `narrow/defensive`, predicted `narrow/exploratory`
  - model: The claim requires a specific structural configuration (rigid support member with axial/radial portions, inner edge of varying radial distance from centerline) combined with a functional result (contact pressure of the sealing lip varying about the sealing interface), tying the structure directly to the achieved effect; this combination of specific structure plus functional outcome narrows scope but reads like an attempt to claim a novel non-uniform-contact-pressure seal design whose full implementation space is still being probed.
  - labeler: specific mechanical seal geometry with asymmetric support member; varying contact pressure; protecting existing rotating equipment seal product
- **US-11776821-B2#9** — gold `narrow/defensive`, predicted `broad/offensive`
  - model: The claim recites only a few functional steps (dispensing, contacting, filling) and a generic protrusion structure defined by relative width/lateral distance, without specifying materials, dimensions, protrusion shape, or dispensing mechanism, leaving many implementation paths covered.
  - labeler: specific semiconductor packaging geometry with substrate protrusion; protecting existing advanced chip packaging product
