"""Score a held-out drummer reference *after* export; never run the detector.

python tools/drummer_reference_review.py export.json reference.json \
    [--native decoded.json] [--tolerance-ms 80] [--output receipt.json]

Reference schema: {"hits": [{"family": "snare", "timestamp_ms": 117}]}.
Existing score documents with families.<family>.reference_ms are also accepted;
other fields, including prior score/native data, are ignored.

Optional native evidence is independently decoded onset times, NOT XSQ cue
timestamps or mapper estimates. Include only actually checked families:
{"proof_level": "decoded_native_fseq", "coverage_ms": [0, 3300],
 "families": {"snare": [], "kick": [350, 950]}}.
An empty array means 'checked and no onsets'; an omitted family means untested.
"decoded_native_video" is also accepted. Each receipt reports what evidence was
supplied; the scorer does not itself decode or authenticate render artifacts.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import json
import math
from pathlib import Path

FAMILIES = frozenset(("kick", "snare", "tom", "hihat", "cymbal"))
PROOF_LEVELS = frozenset(("decoded_native_fseq", "decoded_native_video"))


def _ms(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("timestamps and tolerances must be numbers")
    if not math.isfinite(value) or value < 0:
        raise ValueError("timestamps and tolerances must be finite and nonnegative")
    return value


def _row_ms(row):
    return round(_ms(row["timestamp"]) * 1000, 6)


@dataclass
class _Cue:
    timestamp_ms: float
    family: str
    raw: dict | None = None
    mapped: dict | None = None

    @property
    def evidence_ms(self):
        return _row_ms(self.raw) if self.raw is not None else self.timestamp_ms

    def details(self):
        raw = self.raw or {}
        mapped = self.mapped or {}
        stage = raw.get("scheduler_decision")
        reason = raw.get("rejection_reason")
        if reason and mapped.get("scheduled") is True:
            disposition = "conflicting_audit"
        elif self.mapped is not None and mapped.get("scheduled") is True:
            disposition = "scheduled"
        elif reason:
            disposition = "rejected"
        elif self.mapped is not None and mapped.get("scheduled") is False:
            disposition = "rejected"
            reason = (stage if stage and stage != "scheduled" else
                      "mapper_did_not_schedule")
        elif stage in ("not_submitted", "merge_or_clutter_suppressed"):
            disposition = "rejected"
            reason = stage
        else:
            disposition = "unknown"
        return {
            "family": self.family,
            "timestamp_ms": self.timestamp_ms,
            "raw_timestamp_ms": self.evidence_ms if self.raw is not None else None,
            "matched_evidence_ms": self.evidence_ms,
            "source_onset_index": raw.get("source_onset_index", mapped.get("source_onset_index")),
            "evidence": "raw_and_mapper" if self.raw is not None and self.mapped is not None
            else ("raw_only" if self.raw is not None else "mapper_only"),
            "disposition": disposition,
            "rejection_reason": reason,
            "scheduler_decision": stage,
            "classification_confidence": raw.get("confidence", mapped.get("confidence")),
            "provisional_family": raw.get("provisional_family"),
            "physical_component": mapped.get("physical_component"),
        }


def _pairs(left, right, tolerance):
    """Maximum-cardinality time matches, then minimum total absolute offset.

    Both streams are ordered (noncrossing optimal matches exist for absolute
    differences on a line). Return original indices even on timestamp ties.
    """
    left = sorted(enumerate(left), key=lambda row: row[1])
    right = sorted(enumerate(right), key=lambda row: row[1])
    width = len(right) + 1
    trace = [bytearray(width) for _ in range(len(left) + 1)]
    prior = [(0, 0.0)] * width
    for i, (_, a) in enumerate(left, 1):
        current = [(0, 0.0)] * width
        for j, (_, b) in enumerate(right, 1):
            best, action = prior[j], 1
            if current[j - 1] > best:
                best, action = current[j - 1], 2
            delta = abs(a - b)
            if delta <= tolerance:
                paired = (prior[j - 1][0] + 1, prior[j - 1][1] - delta)
                if paired > best:
                    best, action = paired, 3
            current[j] = best
            trace[i][j] = action
        prior = current
    result = []
    i, j = len(left), len(right)
    while i and j:
        action = trace[i][j]
        if action == 3:
            result.append((left[i - 1][0], right[j - 1][0]))
        i -= action != 2
        j -= action != 1
    return result[::-1]


def _refs(reference):
    if "hits" in reference:
        values = [(hit["family"], _ms(hit["timestamp_ms"])) for hit in reference["hits"]]
    else:
        values = [
            (family, _ms(ms))
            for family, section in reference["families"].items()
            for ms in section["reference_ms"]
        ]
    if any(family not in FAMILIES for family, _ in values):
        raise ValueError("reference contains an unsupported drum family")
    return sorted(values, key=lambda item: (item[1], item[0]))


def _export_cues(export):
    raw_rows = export.get("analysis", {}).get("onset_audit")
    if raw_rows is not None and not isinstance(raw_rows, list):
        raise ValueError("analysis.onset_audit must be a list")
    # A count mismatch is evidence that the exported audit is incomplete.
    expected = export.get("analysis", {}).get("onset_candidate_count")
    completeness = ("unavailable" if raw_rows is None else
                    "partial" if expected is not None and expected != len(raw_rows) else
                    "available")
    mapper_rows = export.get("event_audit")
    if not isinstance(mapper_rows, list):
        raise ValueError("export must contain an event_audit list")
    cues = [_Cue(_row_ms(raw), raw["drum_family"], raw=raw) for raw in (raw_rows or [])]
    by_source = defaultdict(list)
    by_time = defaultdict(list)
    for cue in cues:
        source = cue.raw.get("source_onset_index")
        if source is not None:
            by_source[cue.family, source].append(cue)
        by_time[cue.family, cue.timestamp_ms].append(cue)
    for mapped in mapper_rows:
        family = mapped["type"]
        ms = _row_ms(mapped)
        source = mapped.get("source_onset_index")
        choices = by_source.get((family, source), []) if source is not None else []
        available = [cue for cue in choices if cue.mapped is None]
        source_matched = len(available) == 1
        if not source_matched:
            available = [
                cue for cue in by_time.get((family, ms), ())
                if cue.mapped is None and (
                    source is None or cue.raw.get("source_onset_index") in (None, source)
                )
            ]
        # A coincident positive mapper cue may be a fallback. Only an
        # explicit source ID can link it to an already-rejected raw row.
        if len(available) == 1 and (source_matched
                                    or not available[0].raw.get("rejection_reason")):
            available[0].mapped = mapped
            available[0].timestamp_ms = ms
        else:
            cues.append(_Cue(ms, family, mapped=mapped))
    return completeness, sorted(cues, key=lambda cue: cue.timestamp_ms)


def _native(evidence):
    if evidence is None:
        return None, None, {}
    level = evidence.get("proof_level")
    if level not in PROOF_LEVELS:
        raise ValueError("native evidence must declare a decoded native FSEQ or video proof level")
    lo, hi = map(_ms, evidence["coverage_ms"])
    if hi < lo:
        raise ValueError("native coverage end precedes its start")
    families = evidence["families"]
    if not families.keys() <= FAMILIES:
        raise ValueError("native evidence contains an unsupported drum family")
    decoded = {family: [_ms(ms) for ms in times] for family, times in families.items()}
    if any(not lo <= ms <= hi for times in decoded.values() for ms in times):
        raise ValueError("native onset outside declared decode coverage")
    return level, (lo, hi), decoded


def score(export, reference, *, native=None, tolerance_ms=80, native_tolerance_ms=None):
    tolerance = _ms(tolerance_ms)
    native_tolerance = tolerance if native_tolerance_ms is None else _ms(native_tolerance_ms)
    refs = _refs(reference)
    audit_coverage, cues = _export_cues(export)
    detail = [cue.details() for cue in cues]
    level, coverage, decoded = _native(native)
    matches = {}
    taken = set()

    def assign(left, right):
        for i, j in _pairs([refs[i][1] for i in left],
                           [cues[j].evidence_ms for j in right], tolerance):
            matches[left[i]] = right[j]
            taken.add(right[j])

    for family in sorted(FAMILIES):
        # Prioritize correctly typed cues across all families before attributing
        # a nearby cue to the wrong instrument; true chord hits keep ownership.
        assign([i for i, (f, _) in enumerate(refs) if f == family],
               [j for j, cue in enumerate(cues) if cue.family == family])
    assign([i for i in range(len(refs)) if i not in matches],
           [j for j in range(len(cues)) if j not in taken])

    native_matches = {}
    for family, times in sorted(decoded.items()):
        # Use ALL scheduled same-family cues, so an unrelated scheduled cue
        # cannot donate its native onset to a reviewed hit at the clip boundary.
        scheduled = [j for j, item in enumerate(detail)
                     if item["family"] == family and item["disposition"] == "scheduled"
                     and coverage[0] - native_tolerance <= item["timestamp_ms"] <= coverage[1] + native_tolerance]
        for i, j in _pairs([cues[i].timestamp_ms for i in scheduled], times, native_tolerance):
            native_matches[scheduled[i]] = times[j]

    claimed_by = {j: i for i, j in matches.items()}
    rows = []
    for i, (family, ms) in enumerate(refs):
        row = {"family": family, "reference_ms": ms}
        j = matches.get(i)
        if j is None:
            nearby = [
                {
                    "family": candidates["family"],
                    "timestamp_ms": candidates["timestamp_ms"],
                    "matched_evidence_ms": candidates["matched_evidence_ms"],
                    "disposition": candidates["disposition"],
                    "rejection_reason": candidates["rejection_reason"],
                    "matched_reference": {
                        "family": refs[claimed_by[k]][0], "timestamp_ms": refs[claimed_by[k]][1],
                    },
                }
                for k, candidates in enumerate(detail)
                if k in claimed_by and abs(candidates["matched_evidence_ms"] - ms) <= tolerance
            ]
            if nearby:
                row["nearby_claimed_candidates"] = nearby
                status = "nearby_onset_already_matched"
            else:
                status = ("no_onset_detected" if audit_coverage == "available"
                          else "onset_audit_incomplete")
        else:
            item = detail[j]
            row["candidate"] = {**item, "offset_ms": round(item["matched_evidence_ms"] - ms, 6)}
            if item["disposition"] == "scheduled":
                row["scheduled_offset_from_reference_ms"] = round(item["timestamp_ms"] - ms, 6)
                row["scheduled_within_reference_tolerance"] = abs(item["timestamp_ms"] - ms) <= tolerance
            if item["family"] != family and item["family"] in FAMILIES:
                status = "detected_wrong_family"
            elif item["disposition"] == "rejected":
                status = "rejected_before_render"
            elif item["family"] != family:
                status = "detected_unclassified"
            elif item["disposition"] == "conflicting_audit":
                status = "conflicting_audit"
            elif item["disposition"] != "scheduled":
                status = "detected_disposition_unknown"
            elif j in native_matches:
                status = "native_lit"
                row["native_onset_ms"] = native_matches[j]
                row["native_offset_from_cue_ms"] = round(native_matches[j] - item["timestamp_ms"], 6)
                row["native_offset_from_reference_ms"] = round(native_matches[j] - ms, 6)
                row["native_within_reference_tolerance"] = abs(native_matches[j] - ms) <= tolerance
            elif (family in decoded
                  and coverage[0] <= item["timestamp_ms"] - native_tolerance
                  and item["timestamp_ms"] + native_tolerance <= coverage[1]):
                status = "native_onset_missing"
            else:
                status = "scheduled_not_native_verified"
        row["status"] = status
        rows.append(row)
    counts = defaultdict(Counter)
    for row in rows:
        counts[row["family"]][row["status"]] += 1
    return {
        "schema": "helix.drummer-reference-review.v1",
        "evidence": {
            "onset_audit": audit_coverage,
            "detector": export.get("detector"),
            "fallback_mode": export.get("fallback_mode"),
            "raw_candidate_count": sum(cue.raw is not None for cue in cues),
            "mapper_event_count": sum(cue.mapped is not None for cue in cues),
            "native_proof_level": level,
            "native_reported_file_sha256": native.get("file_sha256") if native is not None else None,
            "native_coverage_ms": coverage,
            "native_checked_families": sorted(decoded),
        },
        "tolerance_ms": tolerance,
        "native_tolerance_ms": native_tolerance,
        "counts_by_family": {name: dict(count) for name, count in sorted(counts.items())},
        "hits": rows,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--native", type=Path)
    parser.add_argument("--tolerance-ms", type=float, default=80)
    parser.add_argument("--native-tolerance-ms", type=float)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        paths = [args.export, args.reference] + ([args.native] if args.native else [])
        identities = {path.resolve() for path in paths}
        if len(identities) != len(paths) or (args.output and args.output.resolve() in identities):
            raise ValueError("export, held-out reference, native evidence and output must be separate files")
        documents = [json.loads(path.read_text(encoding="utf-8")) for path in paths]
        receipt = score(*documents[:2], native=documents[2] if args.native else None,
                        tolerance_ms=args.tolerance_ms, native_tolerance_ms=args.native_tolerance_ms)
        content = json.dumps(receipt, indent=2, allow_nan=False)
        if args.output:
            args.output.write_text(content + "\n", encoding="utf-8")
        else:
            print(content)
    except (KeyError, TypeError, ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
