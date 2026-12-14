# Classifier eval — run `v2-holdout`

Scored claims: **20**  ·  errors: 0  ·  not yet run: 0

## Headline

| Dimension | Accuracy | Cohen's κ | Majority baseline |
|---|---|---|---|
| breadth | 0.75 | -0.14 | 0.90 (always 'narrow') |
| posture | 0.65 | 0.00 | 1.00 (always 'defensive') |
| joint | 0.60 | | |

## Collapse check

No single label exceeds 80% of predictions while beating its gold share by 20%+.

| Breadth/posture pair | Gold | Predicted |
|---|---|---|
| broad/defensive | 2 | 0 |
| broad/offensive | 0 | 3 |
| narrow/defensive | 18 | 13 |
| narrow/exploratory | 0 | 2 |
| narrow/offensive | 0 | 2 |

## Breadth confusion (rows = gold, cols = predicted)

| gold \ pred | broad | narrow | recall |
|---|---|---|---|
| broad | 0 | 2 | 0.00 |
| narrow | 3 | 15 | 0.83 |
| precision | 0.00 | 0.88 | |

## Posture confusion (rows = gold, cols = predicted)

| gold \ pred | defensive | offensive | exploratory | recall |
|---|---|---|---|---|
| defensive | 13 | 5 | 2 | 0.65 |
| offensive | 0 | 0 | 0 | n/a |
| exploratory | 0 | 0 | 0 | n/a |
| precision | 1.00 | 0.00 | 0.00 | |

## Per patent

| Patent | n | breadth acc | posture acc |
|---|---|---|---|
| US-11162350-B2 | 3 | 0.67 | 1.00 |
| US-11229793-B2 | 3 | 1.00 | 0.33 |
| US-11230805-B2 | 3 | 0.00 | 0.00 |
| US-11402190-B2 | 4 | 1.00 | 1.00 |
| US-11545757-B2 | 4 | 0.75 | 0.50 |
| US-11908061-B2 | 3 | 1.00 | 1.00 |

## Disagreements (8)

- **US-11229793-B2#1** — gold `narrow/defensive`, predicted `narrow/offensive`
  - model: The claim includes a specific numerical pulse width range (10-333 microseconds) and a functional 'no paresthesia' limitation, which narrow it relative to generic SCS claims, but the range is still wide enough and the paresthesia-free result broad enough to potentially cover many competing waveform implementations, suggesting an offensive posture aimed at the sub-perception stimulation space.
  - labeler: specific pulse width range + no paresthesia constraint = narrow; established product category
- **US-11229793-B2#30** — gold `narrow/defensive`, predicted `narrow/offensive`
  - model: The claim is limited to a specific pulse width range (10-333 microseconds) and the functional requirement of not creating paresthesia, but these limitations are still broad enough to cover a wide range of waveform implementations and device designs within that space, suggesting an intent to block competitors using similar sub-perception stimulation paradigms rather than protecting one narrow build.
  - labeler: same constraint set as claim 1, near-duplicate
- **US-11545757-B2#1** — gold `narrow/defensive`, predicted `narrow/exploratory`
  - model: The claim requires a specific dual-ended feeding architecture with a PEC reflector at one end and a PMC reflector at the other, driven by anti-phase signals, which are fairly specific structural and functional constraints rather than a generic antenna claim; this suggests a novel combination whose full competitive scope is untested rather than a clearly broad blocking claim or a narrowly implementation-specific one.
  - labeler: specific reflector types and configurations
- **US-11545757-B2#30** — gold `broad/defensive`, predicted `narrow/exploratory`
  - model: The claim requires several specific structural/functional elements working together (dual-fed leaky wave structure with anti-phase feeding at opposite ends, plus co-planar formation of structure and feed point in a lithographic layer), which narrows scope beyond a generic leaky wave antenna, but the combination of differential feeding and planar lithographic integration suggests the applicant is staking out a new design space rather than clearly defending a built product or blocking known competitor approaches.
  - labeler: simpler claim, fewer constraints, covers general dual end-fed planar antenna concept
- **US-11230805-B2#1** — gold `narrow/defensive`, predicted `broad/offensive`
  - model: The claim covers a wide range of sensor types (any one of six listed parameters) and defines steps functionally (acquiring location data, determining treatment chamber data, outputting) without specifying particular algorithms, thresholds, or device structures, making it broad enough to cover many competing implementations that use any of these common sensing modalities to infer device placement.
  - labeler: IoT appliance positioning method; specific sensor type list; protecting existing smart home product
- **US-11230805-B2#9** — gold `narrow/defensive`, predicted `broad/offensive`
  - model: The claim requires only a processor acquiring location data from a sensor and determining/outputting treatment chamber data, with the sensor type limited only to a broad list of alternative parameter categories (light, sound, conductivity, acceleration, temperature, signal strength) rather than specific sensor hardware or algorithms, leaving many implementation paths covered and suggesting an attempt to block a wide range of competitor designs.
  - labeler: IoT appliance positioning method; specific sensor type list; protecting existing smart home product
- **US-11230805-B2#10** — gold `narrow/defensive`, predicted `broad/offensive`
  - model: The claim recites generic steps (acquiring location data, determining a treatment chamber conclusion, outputting it) with only one specificity constraint—that location data is derived from wireless signal strength—without specifying particular hardware, algorithms, or thresholds, making it broadly applicable across many device/appliance implementations and likely intended to cover a wide range of competitor designs using signal-strength-based localization.
  - labeler: IoT appliance positioning method; specific sensor type list; protecting existing smart home product
- **US-11162350-B2#15** — gold `broad/defensive`, predicted `narrow/defensive`
  - model: The claim requires a specific structural component (a strain puck with a strain gauge and an edge engaged by a puck wedge interface for removable coupling) combined with functional steps of real-time analysis and parameter modification, tying the claim closely to a particular hardware implementation rather than claiming the general concept of downhole force-based drilling optimization.
  - labeler: abstract method claim, no specific hardware, covers general real-time drilling optimization
