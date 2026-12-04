# B03 drum review stages and optional abstention

For an audio-driven drummer review, keep the reference video, hit labels, and independently decoded reference channels separate from Helix's detection input. Generate the normal source-derived XSQ and JSON report first. For a blind qualification, use the independently available original WAV; the reference can be used for scoring and clock alignment only.

Review records distinguish: no detected onset, an onset classified as another drum family, an event withheld by the detection or scheduling guard, a cue scheduled but not decoded, and a cue verified or missing in decoded native output. An exporter success or a scheduled cue does not verify surface light or contact motion. Where a detector did not supply a raw audit, do not claim that it saw no onset.

The optional exporter flag `--strict-ambiguous-metal` keeps an ambiguous metal event dark if the existing snare body profile is competitive with the selected hi-hat or cymbal family. It does not turn the cue into a snare, create a new onset, modify an existing attack, toggle layout behavior, or change authored or source-bound input labels. The default remains unchanged. The candidate is an experiment and is not a replacement detector.

On the standalone dry drum WAV, using the held-out Truths video and visible hit times only for scoring, the 3.3-second candidate remained at 3/6 kicks, 0/10 snares, 6/11 hi-hat contacts, and 1/2 cymbals within 80 ms. The rule did not fire in that excerpt. Native xLights 2026.18 verified 66 frames at 50 ms for each run; this is an unchanged failure, not improved visual acceptance. On six independent CC0 Potassium windows or dropout mixes the option suppressed five conflicting metal calls without moving or relabeling any surviving cue, but independent ground truth for those five metal identities was not available. Do not enable this flag by default or offer this result as an owner comparison pass.

The next test needs independently labeled close snare / metal overlaps and separate absence controls. Preserve the established kick/wiring and split-snare retrigger pathways, and leave Starry Night and full-band release gates untouched.

```sh
python tools/drummer_reference_review.py export.json reference.json \
  --native decoded-onsets.json --tolerance-ms 80 --output review-receipt.json
```

The reference JSON provides only held-out timestamps and families under `hits`; see the tool header for field names and optional decoded-evidence format. Leave out native evidence if it has not been independently decoded. The same onset cannot count for two reference hits. Nearby candidates and their rejection reasons are still shown even when one was matched to a different hit.

In the Truths screen, none of the ten expected snare positions had a matching snare. Five match a wrong instrument, and each of the other five has a nearby onset assigned to another expected hit under one-to-one matching. At the first expected snare (~117 ms), a nearby cymbal classification (~139 ms) was itself rejected by the entrance guard. This is a visible, source-specific example of why candidate class and rejection stage must both remain available; it does not prove the physical snare onset by itself.
