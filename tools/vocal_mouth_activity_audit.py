"""Score externally decoded mouth activity against independent reference labels.

Input JSON: {"reference": [[lead, harmony], ...], "observed": [...]}.
Each frame contains two booleans. REST is inactive; eye/outline pixels
must not be counted. This tool does not decode FSEQ or infer singer identity.
"""
import argparse
import json


def audit(reference, observed):
    if not reference or len(reference) != len(observed):
        raise ValueError("Nonempty, equal-length frame timelines required")
    for timeline in (reference, observed):
        if any(not isinstance(f, (list, tuple)) or len(f) != 2
               or any(type(v) is not bool for v in f) for f in timeline):
            raise ValueError("Each frame must contain exactly two booleans")
    pairs = list(zip(map(tuple, reference), map(tuple, observed)))
    result = {"frames": len(pairs), "exact_frames": sum(r == o for r,o in pairs)}
    for label, state in (("silence",(False,False)), ("lead_only",(True,False)),
                         ("harmony_only",(False,True)), ("overlap",(True,True))):
        subset = [o for r,o in pairs if r == state]
        correct = sum(o == state for o in subset)
        result[label] = {"support":len(subset), "correct":correct,
                         "errors":len(subset)-correct,
                         "accuracy":correct/len(subset) if subset else None}
    for i, role in enumerate(("lead","harmony")):
        tp = sum(r[i] and o[i] for r,o in pairs)
        fp = sum(not r[i] and o[i] for r,o in pairs)
        fn = sum(r[i] and not o[i] for r,o in pairs)
        result[role] = {"tp":tp,"fp":fp,"fn":fn,
                        "f1":2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None}
    result["false_dual_frames"] = sum(r != (True,True) and o == (True,True) for r,o in pairs)
    result["all_states_covered"] = all(result[k]["support"] for k in
                                      ("silence","lead_only","harmony_only","overlap"))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("timeline")
    args = parser.parse_args()
    with open(args.timeline, encoding="utf-8") as handle:
        data = json.load(handle)
    print(json.dumps(audit(data["reference"], data["observed"]), indent=2))
